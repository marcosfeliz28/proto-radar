"""Captura diaria: servidor Radar real con Binance simulado y sin base real."""
import json
import os
import socket
import subprocess
import sys
import tempfile
import threading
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
from tools import captura_diaria

SCRIPT = Path(captura_diaria.__file__).resolve()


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

    def capture(self, port):
        run = subprocess.run(
            [sys.executable, '-B', str(SCRIPT), '--port', str(port),
             '--output-dir', str(self.output)],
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

    def test_radar_with_fake_provider(self):
        fake_port = self.serve(fake_binance.make())
        cfg = Config(port=0, request_gap_ms=0, retries=0,
                     api_base=f'http://127.0.0.1:{fake_port}')
        store = Store(str(self.root / 'synthetic.sqlite'))
        store.init()
        scanner = Scanner(cfg, BinanceClient(cfg, store), store, Telegram(Config()))
        scanner.scan_once()
        radar_port = self.serve(make_server(cfg, scanner, store))
        code, capture = self.capture(radar_port)
        self.assertEqual(code, 0)
        self.assertTrue(capture['ok'])
        self.assertEqual(datetime.fromisoformat(capture['started_utc']).utcoffset().total_seconds(), 0)
        routes = capture['routes']
        self.assertEqual(list(routes), list(captura_diaria.ROUTES))
        self.assertTrue(all(v['code'] == 200 for v in routes.values()))
        self.assertTrue(routes['/health']['json']['ok'])
        self.assertIn('rows', routes['/api/state']['json'])
        self.assertIn('episodes', routes['/api/episodes']['json'])
        self.assertIn('coverage', routes['/api/results']['json'])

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
        self.assertEqual(seen, [(path, None, None) for path in captura_diaria.ROUTES])
        routes = capture['routes']
        self.assertEqual(routes['/api/state'], {'code': 302, 'error': 'http_status'})
        self.assertEqual(routes['/api/results'], {'code': 200, 'error': 'invalid_json'})
        self.assertEqual(routes['/health']['json'], {'ok': True, 'nested': [{'safe': 42}]})
        self.assertNotIn('DO_NOT_SAVE', json.dumps(capture))

    def test_default_output_is_outside_checkout(self):
        with patch.dict(os.environ, {'LOCALAPPDATA': str(self.root)}):
            output = captura_diaria.default_output()
        self.assertTrue(output.is_absolute())
        self.assertNotIn(SCRIPT.parents[2], (output, *output.parents))
