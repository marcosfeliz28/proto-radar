"""Captura diaria: servidor Radar real con Binance simulado y sin base real."""
import json
import os
import socket
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from unittest.mock import patch

from protoradar.binance import BinanceClient
from protoradar.config import Config
from protoradar.notify import Telegram
from protoradar.scanner import Scanner
from protoradar.server import make_server
from protoradar.storage import Store
from tests import fake_binance
from tests import test_results_v4
from tools import captura_diaria

SCRIPT = Path(captura_diaria.__file__).resolve()
EVALUATION = SCRIPT.with_name('evaluacion.py')


class CapturaDiariaTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.output = self.root / 'snapshots'

    def serve(self, server):
        worker = threading.Thread(target=server.serve_forever,
                                  kwargs={'poll_interval': 0.02}, daemon=True)
        worker.start()
        self.addCleanup(worker.join, 5)
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        return server.server_port

    def capture(self, port, *flags):
        run = subprocess.run(
            [sys.executable, '-B', str(SCRIPT), '--port', str(port),
             '--output-dir', str(self.output), *flags],
            cwd=self.root, capture_output=True, text=True, timeout=30, check=False,
            env={**os.environ, 'HTTP_PROXY': 'http://127.0.0.1:1',
                 'NO_PROXY': '', 'RADAR_LAN_KEY': 'TEST_ENV_SECRET'},
        )
        files = list(self.output.glob('*.json'))
        self.assertEqual(len(files), 1, run.stderr)
        self.assertRegex(files[0].name, r'^captura-\d{8}T\d{6}\.\d{6}Z\.json$')
        raw = files[0].read_text(encoding='utf-8')
        self.assertNotIn('TEST_ENV_SECRET', raw)
        self.assertEqual(list(self.output.glob('*.tmp')), [])
        return run.returncode, json.loads(raw)

    def _radar_with_fake_provider(self, *flags):
        fake_port = self.serve(fake_binance.make())
        cfg = Config(port=0, request_gap_ms=0, retries=0,
                     api_base=f'http://127.0.0.1:{fake_port}')
        store = Store(str(self.root / 'synthetic.sqlite'))
        store.init()
        scanner = Scanner(cfg, BinanceClient(cfg, store), store, Telegram(Config()))
        scanner.scan_once()
        self.store = store
        now = int(time.time() * 1000)
        for index in range(503):
            test_results_v4.ResultsV4Tests.add(self, f'FAKE{index}USDT', now - index)
        radar_port = self.serve(make_server(cfg, scanner, store))
        code, capture = self.capture(radar_port, *flags)
        self.assertEqual(code, 0)
        self.assertTrue(capture['ok'])
        self.assertEqual(datetime.fromisoformat(capture['started_utc']).utcoffset().total_seconds(), 0)
        routes = capture['routes']
        self.assertEqual(list(routes), list(captura_diaria.ROUTES))
        self.assertTrue(all(v['code'] == 200 for v in routes.values()))
        self.assertTrue(routes['/health']['json']['ok'])
        self.assertIn('rows', routes['/api/state']['json'])
        episodes = routes['/api/episodes']['json']
        self.assertTrue(episodes['complete'])
        self.assertGreaterEqual(episodes['total'], 503)
        self.assertEqual(len({row['id'] for row in episodes['episodes']}), episodes['total'])
        self.assertIn('coverage', routes['/api/results']['json'])

        return routes

    def test_radar_with_fake_provider(self):
        self._radar_with_fake_provider()
        self.assertFalse(any(p.is_dir() for p in self.output.iterdir()))

    def test_complete_capture_can_feed_evaluation(self):
        routes = self._radar_with_fake_provider('--formato-evaluacion')
        pairs = [d for d in self.output.iterdir() if d.is_dir()]
        self.assertEqual(len(pairs), 1)
        self.assertRegex(pairs[0].name, r'^\d{8}T\d{6}Z$')
        self.assertEqual({p.name for p in pairs[0].iterdir()}, {'episodes.json', 'results.json'})
        for name in ('episodes', 'results'):
            payload = json.loads((pairs[0] / f'{name}.json').read_text(encoding='utf-8'))
            self.assertEqual(payload, routes[f'/api/{name}']['json'])
        report = self.root / 'report'
        report.mkdir()
        evaluation = subprocess.run(
            [sys.executable, '-B', str(EVALUATION), str(self.output), str(report),
             '--inicio-ms', str(int(time.time() * 1000) - 2000)],
            cwd=self.root, text=True, capture_output=True, timeout=30, check=False,
        )
        self.assertEqual(evaluation.returncode, 0, evaluation.stderr)
        self.assertIn('muestra insuficiente', (report / 'informe.md').read_text(encoding='utf-8').lower())

    def test_evaluation_pair_not_overwritten(self):
        self.output.mkdir()
        started = datetime.fromisoformat('2026-12-14T04:05:55+00:00')
        existing = self.output / '20261214T040555Z'
        existing.mkdir()
        path = existing / 'episodes.json'
        path.write_text('existing', encoding='utf-8')
        with self.assertRaises(FileExistsError):
            captura_diaria._write_evaluation(self.output, started, {})
        self.assertEqual(path.read_text(encoding='utf-8'), 'existing')
        self.assertEqual(list(existing.iterdir()), [path])

    def test_stopped_server_still_leaves_gap(self):
        # Keep the port reserved but not listening; nothing can answer there.
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as stopped:
            stopped.bind(('127.0.0.1', 0))
            code, capture = self.capture(stopped.getsockname()[1])
        self.assertEqual(code, 1)
        self.assertFalse(capture['ok'])
        self.assertEqual(list(capture['routes']), list(captura_diaria.ROUTES))
        for result in capture['routes'].values():
            self.assertIsNone(result['code'])
            self.assertIn(result['error'], ('connection_refused', 'connection_or_protocol'))

    def test_one_get_per_route_no_redirect_no_credentials(self):
        seen = []

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *_):
                pass

            def do_GET(self):
                seen.append((self.path, self.headers.get('Cookie'), self.headers.get('Authorization')))
                if self.path == '/api/state':
                    self.send_response(302)
                    self.send_header('Location', 'http://example.invalid/')
                    self.end_headers()
                    return
                body = (b'{"value":1e999}' if self.path == '/api/results' else
                        b'{"ok":true,"nested":[{"RADAR_LAN_KEY":"DO_NOT_SAVE","safe":42}]}')
                self.send_response(200)
                self.send_header('Set-Cookie', 's=DO_NOT_SAVE')
                self.end_headers()
                self.wfile.write(body)

        code, capture = self.capture(self.serve(ThreadingHTTPServer(('127.0.0.1', 0), Handler)))
        self.assertEqual(code, 1)
        self.assertEqual(seen, [
            ('/health', None, None), ('/api/state', None, None),
            ('/api/episodes?limit=500&offset=0', None, None), ('/api/results', None, None),
        ])
        routes = capture['routes']
        self.assertEqual(routes['/api/state'], {'code': 302, 'error': 'http_status'})
        self.assertEqual(routes['/api/results'], {'code': 200, 'error': 'invalid_json'})
        self.assertEqual(routes['/health']['json'], {'ok': True, 'nested': [{'safe': 42}]})
        self.assertNotIn('DO_NOT_SAVE', json.dumps(capture))

    def test_changing_total_keeps_only_unique_collected_rows(self):
        seen = []

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *_):
                pass

            def do_GET(self):
                seen.append(self.path)
                if self.path == '/api/episodes?limit=500&offset=0':
                    body = dict(total=501, episodes=[{'id': str(i)} for i in range(500)])
                elif self.path == '/api/episodes?limit=500&offset=500':
                    body = dict(total=502, episodes=[{'id': '499'}, {'id': '500'}])
                else:
                    body = {'ok': True}
                self.send_response(200)
                self.end_headers()
                self.wfile.write(json.dumps(body).encode())

        code, capture = self.capture(
            self.serve(ThreadingHTTPServer(('127.0.0.1', 0), Handler)), '--formato-evaluacion')
        self.assertFalse(any(p.is_dir() for p in self.output.iterdir()))
        self.assertEqual(code, 1)
        self.assertFalse(capture['ok'])
        episodes = capture['routes']['/api/episodes']
        self.assertEqual(episodes['error'], 'episodes_total_changed')
        self.assertEqual((episodes['failed_offset'], episodes['failed_code']), (500, 200))
        self.assertFalse(episodes['json']['complete'])
        self.assertEqual([row['id'] for row in episodes['json']['episodes']],
                         [str(i) for i in range(500)])
        self.assertEqual(seen, ['/health', '/api/state', '/api/episodes?limit=500&offset=0',
                                '/api/episodes?limit=500&offset=500', '/api/results'])

    def test_duplicate_id_with_stable_total_is_incomplete(self):
        first = {'code': 200, 'received_bytes': 10,
                 'json': {'total': 501, 'episodes': [{'id': str(i)} for i in range(500)]}}
        last = {'code': 200, 'received_bytes': 10,
                'json': {'total': 501, 'episodes': [{'id': '499'}]}}
        with patch.object(captura_diaria, '_capture_route', side_effect=[first, last]):
            result = captura_diaria._capture_episodes(1)
        self.assertFalse(result['json']['complete'])
        self.assertEqual(len(result['json']['episodes']), 500)
        self.assertEqual(result['error'], 'episodes_duplicate_id')

    def test_pagination_budgets_stop_before_more_requests(self):
        first = {'code': 200, 'received_bytes': 10,
                 'json': {'total': 501, 'episodes': [{'id': str(i)} for i in range(500)]}}
        for cap, error in [('MAX_EPISODE_PAGES', 'episodes_pages_limit'),
                           ('MAX_EPISODE_BYTES', 'episodes_bytes_limit')]:
            with self.subTest(cap=cap), patch.object(captura_diaria, cap,
                                                     1 if cap.endswith('PAGES') else 10):
                with patch.object(captura_diaria, '_capture_route', return_value=first) as request:
                    result = captura_diaria._capture_episodes(1)
                self.assertEqual(request.call_count, 1)
                self.assertEqual(result['error'], error)
                self.assertFalse(result['json']['complete'])

    def test_default_output_is_outside_checkout(self):
        with patch.dict(os.environ, {'LOCALAPPDATA': str(self.root)}):
            output = captura_diaria.default_output()
        self.assertTrue(output.is_absolute())
        self.assertNotIn(SCRIPT.parents[2], (output, *output.parents))
