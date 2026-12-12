"""Integración de los paneles con el radar local y Chromium opcional."""
from __future__ import annotations

import ast
import http.client
import importlib.util
import json
import os
import re
import shutil
import subprocess
import tempfile
import threading
import unittest
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from protoradar.binance import BinanceClient
from protoradar.config import Config
from protoradar.scanner import Scanner
from protoradar.server import SECURITY_HEADERS, make_server
from protoradar.storage import Store
from tests import fake_binance, test_results_v4


def serve(test, server):
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    test.addCleanup(thread.join, 5)
    test.addCleanup(server.server_close)
    test.addCleanup(server.shutdown)
    return f'http://127.0.0.1:{server.server_port}'


def literal_codes(expression):
    # Extract result literals, skipping conditions and dictionary lookups.
    if isinstance(expression, ast.Constant) and isinstance(expression.value, str):
        return {expression.value}
    if isinstance(expression, ast.IfExp):
        return literal_codes(expression.body) | literal_codes(expression.orelse)
    if isinstance(expression, ast.BoolOp):
        return set().union(*(literal_codes(value) for value in expression.values))
    return set()


class CoverageCatalogTests(unittest.TestCase):
    def test_panel_knows_all_engine_coverage_codes(self):
        app = Path(__file__).resolve().parents[1]
        script = (app / 'web/next/app.js').read_text(encoding='utf-8')
        catalog = script.split('const coverageLabels = {', 1)[1].split('};', 1)[0]
        translated = set(re.findall(r"\b(\w+):\s*'[^']+'", catalog))

        fields = {'coverage_status', 'coverage_reason', 'terminal_reason', 'terminal_cause'}
        # The engine also emits these fields through helper arguments and locals.
        argument_positions = {
            '_pending': (1, 2), 'mark_pending': (0,), 'close_unverifiable': (2, 3),
            '_finish_missing': (2,), 'consume_entry_page': (4,),
        }
        locals_with_codes = {'reason', 'kind', 'terminal_reason', 'quality', 'cause'}
        for filename in ('scanner.py', 'tracker.py'):
            tree = ast.parse((app / 'protoradar' / filename).read_text(encoding='utf-8'))
            emitted = set()
            for node in ast.walk(tree):
                if isinstance(node, ast.keyword) and node.arg in fields:
                    emitted.update(literal_codes(node.value))
                if isinstance(node, ast.Assign):
                    for target in node.targets:
                        if isinstance(target, ast.Name) and target.id in locals_with_codes:
                            emitted.update(literal_codes(node.value))
                        if (isinstance(target, ast.Subscript) and isinstance(target.slice, ast.Constant)
                                and target.slice.value in fields):
                            emitted.update(literal_codes(node.value))
                if isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
                    for index in argument_positions.get(node.func.id, ()):
                        if index < len(node.args):
                            emitted.update(literal_codes(node.args[index]))
                if isinstance(node, ast.FunctionDef) and node.name == '_pending':
                    for default in node.args.defaults:
                        emitted.update(literal_codes(default))
                if isinstance(node, ast.FunctionDef) and node.name in {'_validated_initial', 'fetch_block'}:
                    for result in (value.value for value in ast.walk(node) if isinstance(value, ast.Return)):
                        emitted.update(literal_codes(result.elts[1] if isinstance(result, ast.Tuple) else result))
            with self.subTest(module=filename):
                self.assertTrue(emitted)
                self.assertEqual(emitted - translated, set(), 'Códigos emitidos sin traducción')


class NextV4Tests(unittest.TestCase):
    def setUp(self):
        directory = self.enterContext(tempfile.TemporaryDirectory())
        self.store = Store(str(Path(directory) / 'radar.sqlite'))
        self.store.init()
        source = serve(self, fake_binance.make())
        self.cfg = Config(port=0, request_gap_ms=0, retries=0, api_base=source, min_net_rr=1.25)
        client = BinanceClient(self.cfg, self.store)
        self.addCleanup(client.close)
        self.scanner = Scanner(self.cfg, client, self.store)
        self.scanner.scan_once()
        self.server = make_server(self.cfg, self.scanner, self.store)
        self.base = serve(self, self.server)

    def request(self, path, host=None):
        connection = http.client.HTTPConnection('127.0.0.1', self.server.server_port, timeout=5)
        self.addCleanup(connection.close)
        connection.request('GET', path, headers={'Host': host} if host else {})
        response = connection.getresponse()
        return response.status, dict(response.getheaders()), response.read()

    def test_static_routes_share_security_headers_and_host_check(self):
        for path, mime in (
            ('/', 'text/html; charset=utf-8'),
            ('/clasico/', 'text/html; charset=utf-8'),
            ('/app.js', 'text/javascript; charset=utf-8'),
            ('/style.css', 'text/css; charset=utf-8'),
            ('/clasico/app.js', 'text/javascript; charset=utf-8'),
            ('/clasico/style.css', 'text/css; charset=utf-8'),
            ('/next/app.js', 'text/javascript; charset=utf-8'),
            ('/next/style.css', 'text/css; charset=utf-8'),
        ):
            with self.subTest(path=path):
                code, headers, _ = self.request(path)
                self.assertEqual(code, 200)
                self.assertEqual(headers['Content-Type'], mime)
                self.assertEqual({key: headers[key] for key in SECURITY_HEADERS}, SECURITY_HEADERS)
                self.assertEqual(self.request(path, 'external.invalid')[0], 403)
        self.assertIn(b'data-radar-api="true"', self.request('/')[2])
        self.assertIn(b'id="rows"', self.request('/clasico/')[2])
        self.assertNotIn(b'data-radar-api', self.request('/clasico/')[2])
        self.assertEqual(self.request('/app.js')[2], self.request('/next/app.js')[2])
        self.assertEqual(self.request('/style.css')[2], self.request('/next/style.css')[2])
        self.assertNotEqual(self.request('/app.js')[2], self.request('/clasico/app.js')[2])
        self.assertNotEqual(self.request('/style.css')[2], self.request('/clasico/style.css')[2])
        self.assertEqual(self.request('/fixtures/state.json')[0], 404)

    def test_legacy_redirects_are_local_temporary_and_uncached(self):
        for path, destination in (('/next/', '/'), ('/next', '/'), ('/clasico', '/clasico/')):
            with self.subTest(path=path):
                status, headers, body = self.request(path)
                self.assertEqual((status, headers['Location'], body), (307, destination, b''))
                self.assertEqual(headers['Cache-Control'], 'no-store')
                self.assertEqual(self.request(path, 'external.invalid')[0], 403)

    def test_engine_episodes_and_results_show_coverage_and_excluded_excursions(self):
        episodes = json.loads(self.request('/api/episodes')[2])['episodes']
        opened = next(episode for episode in episodes if episode['symbol'] == 'PUMPUSDT')
        self.assertEqual(opened['category'], 'en_curso')
        self.assertEqual(opened['coverage']['reason'], 'initial_trades_not_fetched')

        self.seed_episodes()
        results = json.loads(self.request('/api/results')[2])
        self.assertEqual(results['excursions']['sample'], results['coverage']['completado'] - 1)
        self.assertIn('Excursiones: 1 episodio completado sin MFE y MAE finitos.', results['notes'])

    def seed_episodes(self):
        now = self.scanner.snapshot()['server_now_ms']
        insert = test_results_v4.ResultsV4Tests.add
        insert(self, 'NEXTRECOVER', now - 1_500_000)
        insert(self, 'NEXTOVERDUE', now - 7_200_000, market_deadline_ms=now - 1)
        insert(self, 'NEXTGAP', now - 400_000, closed=now - 200_000, metric_valid=False,
               result='DATOS_INCOMPLETOS', terminal_cause='recovery_deadline',
               partial_observation={'tp_hit': 1, 'mfe_r': 0.5, 'mae_r': 0.1})
        insert(self, 'NEXTOVERLAP', now - 600_000, closed=now - 100_000,
               metric_valid=False, result='INVALIDA')
        policy_results = {
            name: dict(closed=now - 100_000, result=name.upper() if index == 1 else 'STOP',
                       net_r=1.25 if index == 1 else -0.75, ambiguous=False)
            for index, name in enumerate(('tp1', 'tp2', 'tp3'), 1)
        }
        insert(self, 'NEXTOVERLAP', now - 1_200_000, closed=now - 300_000,
               policy_results=policy_results)
        insert(self, 'NEXTBADMFE', now - 700_000, closed=now - 100_000,
               mfe_r=float('inf'), policy_results=policy_results)
        for index in range(22):
            insert(self, f'NEXT{index:02}', now - 1_000_000 - index * 300_000,
                   closed=now - 100_000, rr_target=1 if index == 0 else 2, policy_results=policy_results)

    @unittest.skipUnless(importlib.util.find_spec('playwright'), 'Navegador omitido: falta Playwright Python')
    def test_chromium_live_views_polling_pagination_and_offline(self):
        from playwright.sync_api import Error, sync_playwright
        executable = os.getenv('RADAR_TEST_CHROMIUM') or shutil.which('chromium')
        with sync_playwright() as play:
            if not executable and not Path(play.chromium.executable_path).is_file():
                self.skipTest('Navegador omitido: falta Chromium')
            # Un launcher instalado puede apuntar a un binario ausente. Igual
            # que test_browser.py, se comprueba el entorno antes de abrir la app.
            selected = executable or play.chromium.executable_path
            try:
                probe = subprocess.run([selected, '--version'], capture_output=True, text=True, timeout=10)
            except (OSError, subprocess.TimeoutExpired) as error:
                self.skipTest(f'Navegador omitido: Chromium no ejecutable: {error}')
            if probe.returncode != 0:
                self.skipTest(f'Navegador omitido: Chromium --version termina en {probe.returncode}: '
                              + (probe.stderr or probe.stdout).strip()[:500])
            try:
                browser = play.chromium.launch(executable_path=executable, headless=True)
            except Error as error:
                if 'Executable doesn' in str(error) or 'missing dependencies' in str(error):
                    self.skipTest(f'Navegador omitido: Chromium no disponible: {error}')
                raise
            with browser:
                capture = os.getenv('RADAR_NEXT_EVIDENCE')
                if capture:
                    Path(capture).mkdir(parents=True, exist_ok=True)
                    print(f'Chromium {browser.version}, capturas: {capture}', flush=True)
                self.seed_episodes()
                for width, height in ((390, 844), (1280, 960)):
                    with self.subTest(width=width):
                        self.check_views(browser, width, height, capture, exercise_states=width == 1280)

    def check_bookmarks_and_capture(self, context, width, capture):
        # Isolate the navigation checks so their cancelled polling requests cannot
        # contaminate the existing overlap check on a different browser page.
        page = context.new_page()
        try:
            page.set_default_timeout(10000)
            for fragment in ('#/detalle/ABCUSDT', '#detail/ABCUSDT'):
                page.goto(self.base + '/next/' + fragment)
                self.assertEqual(page.url, self.base + '/' + fragment)
                self.assertTrue(page.locator('#view-detail').is_visible())
                self.assertEqual(page.evaluate('detailSymbol()'), 'ABCUSDT')
            if capture:
                page.goto(self.base + '/')
                page.locator('#radar-list .symbol-button').first.wait_for()
                page.screenshot(path=str(Path(capture) / f'raiz-{width}.png'))
                page.goto(self.base + '/clasico/')
                page.locator('#rows article h2').first.wait_for()
                page.screenshot(path=str(Path(capture) / f'clasico-{width}.png'))
        finally:
            page.close()

    def check_views(self, browser, width, height, capture, exercise_states):
        context = browser.new_context(viewport={'width': width, 'height': height},
                                      is_mobile=width == 390, has_touch=width == 390,
                                      reduced_motion='reduce')
        try:
            self.check_bookmarks_and_capture(context, width, capture)
            page = context.new_page()
            page.set_default_timeout(10000)
            errors, requests, active, overlap = [], [], set(), []
            page.on('pageerror', lambda error: errors.append(str(error)))
            page.on('console', lambda msg: errors.append(msg.text) if msg.type == 'error' else None)

            def track_request(request):
                url = urlsplit(request.url)
                requests.append(url)
                if url.path.startswith('/api/'):
                    if url.path in active:
                        overlap.append(url.path)
                    active.add(url.path)

            page.on('request', track_request)
            page.on('requestfinished', lambda request: active.discard(urlsplit(request.url).path))
            page.on('requestfailed', lambda request: active.discard(urlsplit(request.url).path))
            page.goto(self.base + '/')
            page.locator('#mode-ribbon').get_by_text('Datos simulados', exact=True).wait_for()
            page.locator('#radar-list .symbol-button').first.wait_for()
            self.assertTrue(page.locator('.copy-button').first.is_visible())
            self.assertFalse(page.locator('#scenario-button').is_visible())

            def snapshot(view):
                self.assertTrue(page.evaluate('document.documentElement.scrollWidth <= innerWidth + 1'))
                if capture:
                    page.screenshot(path=str(Path(capture) / f'{width}-{view}.png'), full_page=True)

            snapshot('radar')
            page.locator('.radar-card').filter(has=page.locator('.copy-button')).first.locator('.symbol-button').click()
            page.get_by_role('heading', name='Historial reciente').wait_for()
            self.assertFalse(page.locator('.detail-copy').is_disabled())
            detail_filter = page.locator('#detail-content .filter-note')
            self.assertIn('1,25 R', detail_filter.inner_text())
            self.assertIn('0,14 %', detail_filter.inner_text())
            snapshot('detalle')
            page.get_by_role('button', name='Volver al radar').click()
            page.locator('#view-radar').wait_for()
            page.locator('[data-route=tracking]:visible').click()
            page.locator('#more-episodes').wait_for()
            self.assertEqual(page.locator('.episode-card').count(), 20)
            engine_episode = page.locator('.episode-card').filter(
                has=page.get_by_role('heading', name='PUMPUSDT', exact=True))
            self.assertIn('Cobertura: Operaciones iniciales pendientes de descarga',
                          engine_episode.inner_text())
            if capture:
                page.screenshot(path=str(Path(capture) / f'{width}-seguimiento-ord014.png'))
            page.locator('#category-filter').select_option('completado')
            page.wait_for_function("() => document.querySelectorAll('.episode-card .complete').length === 20")
            with page.expect_request(lambda request: 'offset=20' in request.url):
                page.locator('#more-episodes').click()
            page.wait_for_function("() => document.querySelectorAll('.episode-card').length >= 22")
            page.evaluate('window.scrollTo(0, 680)')
            before = page.evaluate('window.scrollY')
            with page.expect_response(lambda response: '/api/episodes?' in response.url, timeout=8000):
                pass
            page.wait_for_function("() => !refreshInFlight && document.querySelectorAll('.episode-card').length >= 22")
            self.assertEqual(page.locator('#category-filter').input_value(), 'completado')
            self.assertEqual(page.evaluate('window.scrollY'), before)
            page.locator('#category-filter').select_option('no_verificable')
            page.locator('.episode-card.unverified').first.wait_for()
            unverified = page.locator('.episode-card.unverified').first.inner_text()
            self.assertIn('N/D', unverified)
            self.assertIn('0,5 R', unverified)
            self.assertEqual(page.locator('#tracking-summary .excluded strong').inner_text(), '1')
            self.assertTrue(any(parse_qs(url.query).get('category') == ['no_verificable'] for url in requests))
            page.evaluate('window.scrollTo(0, 0)')
            snapshot('seguimiento')
            page.locator('[data-route=results]:visible').click()
            page.locator('.policy-card').first.wait_for()
            self.assertEqual(page.locator('#coverage-grid .coverage-count').count(), 7)
            self.assertEqual(page.locator('.policy-label').all_text_contents(), ['TP1', 'TP2', 'TP3'])
            self.assertIn('Configuraciones de la cohorte', page.locator('#config-groups').inner_text())
            self.assertIn('Plazo de recuperación vencido', page.locator('#cause-line').inner_text())
            self.assertIn('1,25 R', page.locator('.policy-card').first.inner_text())
            self.assertIn('Excursiones: 1 episodio', page.locator('#sample-note').inner_text())
            snapshot('resultados')
            self.assertEqual(errors, [])
            if exercise_states:
                self.check_operational_states(page)
                self.check_results_messages(page)
            self.assertTrue({'/api/state', '/api/history', '/api/episodes', '/api/results'} <=
                            {url.path for url in requests})
            own = urlsplit(self.base)
            self.assertTrue(all((url.scheme, url.netloc) == (own.scheme, own.netloc) for url in requests))
            self.assertTrue(all('/fixtures/' not in url.path for url in requests))
            self.assertEqual(overlap, [])
        finally:
            context.close()

    def check_results_messages(self, page):
        results_path = '**/api/results'
        state_path = '**/api/state'
        page.locator('[data-route=results]:visible').click()

        def no_sample(route):
            response = route.fetch()
            data = response.json()
            data['coverage']['reconciled'] = False
            for policy in data['policies'].values():
                policy['sample'] = 0
            route.fulfill(response=response, json=data)

        def live_mode(route):
            response = route.fetch()
            route.fulfill(response=response, json={**response.json(), 'data_mode': 'live'})

        page.route(results_path, no_sample)
        page.route(state_path, live_mode)
        page.evaluate('refreshLive()')
        self.assertFalse(page.locator('#mode-ribbon').is_visible())
        self.assertIn('recuentos no coinciden', page.locator('#reconcile-badge').inner_text())
        self.assertEqual(set(page.locator('.policy-stats dd').all_text_contents()), {'N/D'})
        page.unroute(results_path, no_sample)
        page.unroute(state_path, live_mode)

    def check_operational_states(self, page):
        page.locator('[data-route=radar]:visible').click()
        page.wait_for_function('() => !refreshInFlight')
        original = self.scanner.snapshot()
        self.addCleanup(self.scanner._publish, **{
            key: original[key] for key in ('status', 'rows', 'api_paused')
        })

        def refresh():
            page.evaluate('refreshLive()')

        self.scanner._publish(status='Parcial (pausa API)', api_paused=True)
        refresh()
        self.assertIn('Pausa del proveedor', page.locator('#operational-message').inner_text())
        self.assertEqual(page.locator('.copy-button').count(), 0)
        self.scanner._publish(status='Sin conexión', api_paused=False, rows=[])
        refresh()
        self.assertIn('Sin conexión', page.locator('#operational-message').inner_text())
        self.assertGreater(page.locator('.radar-card').count(), 0)
        self.assertEqual(page.locator('.copy-button').count(), 0)
        old_rows = [dict(row, observed=row['observed'] - 1_800_000) for row in original['rows']]
        self.scanner._publish(status='Conectado', rows=old_rows)
        refresh()
        self.assertIn('Datos antiguos', page.locator('#operational-message').inner_text())
        self.scanner._publish(status='Conectado', rows=[])
        refresh()
        self.assertIn('Sin señales', page.locator('#operational-message').inner_text())
        self.scanner._publish(rows=original['rows'])
        refresh()
        self.assertGreater(page.locator('.copy-button').count(), 0)
        state_path = '**/api/state'
        fail = lambda route: route.abort('internetdisconnected')
        page.route(state_path, fail)
        refresh()
        self.assertIn('Últimos datos conservados', page.locator('#connection-message').inner_text())
        self.assertGreater(page.locator('.radar-card').count(), 0)
        self.assertEqual(page.locator('.copy-button').count(), 0)
        page.unroute(state_path, fail)
        refresh()
        self.assertFalse(page.locator('#connection-message').is_visible())


if __name__ == '__main__':
    unittest.main()
