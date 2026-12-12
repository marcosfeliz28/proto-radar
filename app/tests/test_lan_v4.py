"""Pruebas LAN: HTTP real solo en loopback; las IP ajenas son sintéticas."""
from __future__ import annotations

import http.client
import io
import os
import re
import stat
import tempfile
import threading
import unittest
import urllib.parse
from contextlib import contextmanager, redirect_stdout
from pathlib import Path
from unittest.mock import Mock, patch

from protoradar.config import Config, ConfigError
from protoradar.server import LAN_COOKIE, LAN_LOGIN, LAN_LOGIN_SCRIPT, LAN_TTL, SECURITY_HEADERS, make_server

KEY = 'test-only synthetic key!'
PRIVATE = '192.168.200.10'
OTHER = '10.20.30.50'


class Clock:
    now = 1000

    def __call__(self):
        return self.now


class TestLan(unittest.TestCase):
    @contextmanager
    def listen(self, *, enabled=True, peer='127.0.0.1', destination='127.0.0.1', key=KEY, db='unused.sqlite'):
        clock = Clock()
        cfg = Config(host='127.0.0.1', port=0, lan=enabled, lan_key=key, db_path=db)
        scanner = Mock()
        scanner.snapshot.return_value = dict(version=1, updated=1000, started=1000, interval=60,
                                             status='Conectado', server_now_ms=1000_000)
        scanner.client.clock = clock
        store = Mock()
        store.healthy.return_value = True
        with patch('protoradar.server._LanAccess.announce'):
            with make_server(cfg, scanner, store, clock=clock) as server:
                original = server.RequestHandlerClass

                class Handler(original):
                    def setup(self):
                        self.client_address = (peer, self.client_address[1])
                        super().setup()

                    def address_on_server(self):
                        return destination

                server.RequestHandlerClass = Handler
                worker = threading.Thread(target=server.serve_forever, kwargs={'poll_interval': .01}, daemon=True)
                worker.start()
                port = server.server_port
                host = f'[{destination}]:{port}' if ':' in destination else f'{destination}:{port}'

                def request(method, path, *, data=None, headers=None):
                    all_headers = {'Host': host, **(headers or {})}
                    with self.subTest(method=method, path=path):
                        client = http.client.HTTPConnection('127.0.0.1', port, timeout=3)
                        try:
                            client.request(method, path, body=data, headers=all_headers)
                            res = client.getresponse()
                            body = res.read()
                            res_headers = dict(res.getheaders())
                        finally:
                            client.close()
                        for header, value in SECURITY_HEADERS.items():
                            self.assertEqual(res_headers.get(header), value)
                        return res.status, res_headers, body

                def login(value=KEY, *, cookie=None, origin=None):
                    headers = {'Content-Type': 'application/x-www-form-urlencoded',
                               'Origin': f'http://{host}' if origin is None else origin}
                    if cookie:
                        headers['Cookie'] = cookie
                    return request('POST', LAN_LOGIN, data=urllib.parse.urlencode({'key': value}),
                                   headers=headers)
                try:
                    yield request, login, clock, port
                finally:
                    server.shutdown()
                    worker.join(3)

    def test_default_is_unchanged(self):
        cfg = Config.from_env({'RADAR_LAN_KEY': 'short'})
        self.assertFalse(cfg.lan)
        self.assertEqual(cfg.host, '127.0.0.1')
        for host in (PRIVATE, '0.0.0.0', '::'):
            with self.assertRaises(ConfigError):
                Config.from_env({'HOST': host, 'RADAR_LAN': '0'})
        with self.listen(enabled=False) as (req, _, _, _):
            self.assertEqual(req('GET', '/next/')[0], 307)
            self.assertEqual(req('GET', LAN_LOGIN)[0], 404)
            self.assertEqual(req('POST', LAN_LOGIN)[0], 405)
            self.assertEqual(req('GET', '/health')[0], 200)

    def test_opt_in_configuration_and_loopback_bypass(self):
        self.assertEqual(Config.from_env({'RADAR_LAN': '1'}).host, '0.0.0.0')
        self.assertEqual(Config.from_env({'RADAR_LAN': '1', 'HOST': '::1'}).host, '::')
        with self.assertRaises(ConfigError):
            Config.from_env({'RADAR_LAN': '1', 'HOST': '192.0.2.1'})
        with self.assertRaisesRegex(ConfigError, '16'):
            Config.from_env({'RADAR_LAN': '1', 'RADAR_LAN_KEY': 'short'})
        self.assertNotIn(KEY, repr(Config.from_env({'RADAR_LAN': '1', 'RADAR_LAN_KEY': KEY})))
        with self.listen() as (req, _, _, port):
            self.assertEqual(req('GET', '/health')[0], 200)
            self.assertEqual(req('GET', '/next/', headers={'Host': f'localhost:{port}'})[0], 307)

    def test_private_only_and_correct_interface_host_and_port(self):
        for peer, dest in (('10.0.0.2', PRIVATE), ('172.16.0.2', PRIVATE), ('192.168.0.2', PRIVATE),
                           ('169.254.0.2', PRIVATE), ('fe80::12', 'fe80::20'), ('fd34::12', 'fd34::20'),
                           ('::ffff:192.168.0.2', PRIVATE)):
            with self.subTest(peer=peer), self.listen(peer=peer, destination=dest) as (req, _, _, port):
                self.assertEqual(req('GET', '/health')[0], 401)
                self.assertEqual(req('GET', '/health', headers={'Host': f'{OTHER}:{port}'})[0], 403)
                self.assertEqual(req('GET', '/health', headers={'Host': f'localhost:{port}'})[0], 403)
                self.assertEqual(req('GET', '/health', headers={'Host': f'{PRIVATE}:1'})[0], 403)
        for peer in ('8.8.8.8', '100.64.0.1', '192.0.2.2', '2001:4860::1'):
            with self.subTest(peer=peer), self.listen(peer=peer, destination=PRIVATE) as (req, _, _, _):
                self.assertEqual(req('GET', LAN_LOGIN)[0], 403)
                self.assertEqual(req('GET', '/health')[0], 403)

    def test_every_route_is_protected_except_login_page_and_its_script(self):
        with self.listen(peer=OTHER, destination=PRIVATE) as (req, _, _, _):
            for path in ('/', '/next/', '/clasico/', '/clasico', '/clasico/app.js', '/clasico/style.css',
                          '/app.js', '/style.css', '/favicon.svg', '/next/app.js', '/next/style.css',
                         '/health', '/api/state', '/api/history.csv', '/api/episodes', '/api/results', '/absent'):
                code, _, body = req('GET', path)
                self.assertEqual(code, 401)
                self.assertNotIn(KEY.encode(), body)
            code, _, body = req('GET', LAN_LOGIN)
            self.assertEqual(code, 200)
            self.assertIn(b'method="post"', body)
            self.assertIn(b'type="password"', body)
            self.assertEqual(req('HEAD', '/next/app.js')[::2], (401, b''))
            self.assertEqual(req('GET', LAN_LOGIN_SCRIPT)[0], 200)

    def test_cookie_is_distinct_strict_private_and_expires(self):
        with self.listen(peer=OTHER, destination=PRIVATE) as (req, login, clock, _):
            code, headers, body = login(origin='http://unrelated.invalid')
            self.assertEqual(code, 403)
            self.assertNotIn('Set-Cookie', headers)
            code, headers, body = login()
            self.assertEqual((code, body), (204, b''))
            cookie = headers['Set-Cookie']
            self.assertRegex(cookie, rf'^{LAN_COOKIE}=[A-Za-z0-9_-]{{43}};')
            self.assertNotIn(KEY, cookie)
            self.assertIn('HttpOnly; SameSite=Strict', cookie)
            self.assertLessEqual(int(re.search(r'Max-Age=(\d+)', cookie)[1]), 30*86400)
            with_cookie = {'Cookie': cookie.split(';')[0]}
            self.assertEqual(req('GET', '/next/', headers=with_cookie)[0], 307)
            for path in ('/', '/clasico/', '/clasico/app.js', '/clasico/style.css'):
                self.assertEqual(req('GET', path, headers=with_cookie)[0], 200)
            self.assertEqual(req('GET', '/health', headers=with_cookie)[0], 200)
            clock.now += LAN_TTL
            self.assertEqual(req('GET', '/health', headers=with_cookie)[0], 401)
            self.assertEqual(req('GET', '/health', headers={'Cookie': f'{LAN_COOKIE}=invalid'})[0], 401)

    def test_five_wrong_attempts_and_injected_clock(self):
        with self.listen(peer=OTHER, destination=PRIVATE) as (_, login, clock, _):
            for _ in range(5):
                self.assertEqual(login('not the key')[0], 401)
            code, headers, _ = login()
            self.assertEqual(code, 429)
            self.assertEqual(headers['Retry-After'], '60')
            clock.now += 59
            self.assertEqual(login()[1]['Retry-After'], '1')
            clock.now += 1
            self.assertEqual(login()[0], 204)

    def test_non_login_methods_cannot_write(self):
        with self.listen(peer=OTHER, destination=PRIVATE) as (req, login, _, _):
            headers = {'Cookie': login()[1]['Set-Cookie'].split(';')[0]}
            for method in ('POST', 'PUT', 'DELETE', 'PATCH', 'OPTIONS'):
                self.assertEqual(req(method, '/api/state')[0], 401)
                code, res, _ = req(method, '/api/state', headers=headers)
                self.assertEqual(code, 405)
                self.assertEqual(res['Allow'], 'GET, HEAD')

    def test_generated_key_persists_privately_and_never_reaches_http(self):
        with tempfile.TemporaryDirectory() as tmp:
            db = str(Path(tmp) / 'radar.sqlite')
            path = Path(tmp) / '.env.radar-lan-key'
            console = io.StringIO()
            with (redirect_stdout(console), self.listen(peer=OTHER, destination=PRIVATE, key='', db=db)
                  as (req, login, _, _)):
                secret = path.read_text(encoding='ascii')
                self.assertRegex(secret, r'^[A-Za-z0-9_-]{32}$')
                self.assertNotIn(secret.encode(), req('GET', LAN_LOGIN)[2])
                self.assertEqual(login(secret)[0], 204)
            self.assertNotIn(secret, console.getvalue())
            if os.name != 'nt':
                self.assertEqual(stat.S_IMODE(path.stat().st_mode), 0o600)
            with self.listen(peer=OTHER, destination=PRIVATE, key='', db=db) as (_, login, _, _):
                self.assertEqual(login(secret)[0], 204)
            if os.name != 'nt':
                path.chmod(0o644)
                with self.assertRaises(ConfigError):
                    with self.listen(key='', db=db):
                        self.fail('El servidor no debería escuchar con un archivo legible por terceros')


if __name__ == '__main__':
    unittest.main()
