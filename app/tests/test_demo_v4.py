"""Recorrido determinista por HTTP local con cliente, escáner y base reales."""
import argparse
import http.client
import json
import socket
import tempfile
import threading
import unittest
from contextlib import contextmanager
from decimal import Decimal
from pathlib import Path
from unittest.mock import patch

from protoradar.binance import BinanceClient, RateLimited
from protoradar.config import Config
from protoradar.scanner import Scanner
from protoradar.server import make_server
from protoradar.storage import Store
from tests.fake_binance import DemoClock, make
from tests.scenarios import DEMO_SCENARIOS, DEMO_START, STEP


@contextmanager
def running(server):
    with server:
        thread = threading.Thread(target=server.serve_forever, args=(0.01,), daemon=True)
        thread.start()
        try:
            yield server
        finally:
            server.shutdown()
            thread.join()


@contextmanager
def loopback_only():
    connect = socket.create_connection

    def local_connection(address, *args, **kwargs):
        if address[0] != '127.0.0.1':
            raise AssertionError(f'Destino ajeno a la demo: {address[0]}')
        return connect(address, *args, **kwargs)

    with patch('socket.create_connection', local_connection), patch(
        'urllib.request.getproxies', return_value={}
    ):
        yield


def get(server, path):
    conn = http.client.HTTPConnection('127.0.0.1', server.server_port, timeout=3)
    try:
        conn.request('GET', path)
        response = conn.getresponse()
        return response.status, response.getheaders(), response.read()
    finally:
        conn.close()


class DemoV4Tests(unittest.TestCase):
    def test_provider_windows_and_deterministic_bytes(self):
        clock = DemoClock(DEMO_START + 9 * STEP + 1000)
        with loopback_only(), running(make(clock=clock, scenario='todos')) as first, running(
            make(clock=clock, scenario='todos')
        ) as second:
            for symbol in (*DEMO_SCENARIOS.values(), 'BTCUSDT'):
                with self.subTest(symbol=symbol):
                    url = f'/fapi/v1/klines?symbol={symbol}&interval=5m'
                    rows = json.loads(get(first, url)[2])
                    start, stop = rows[0][0], rows[-1][6]
                    trades_url = f'/fapi/v1/aggTrades?symbol={symbol}'
                    window = f'&startTime={start}&endTime={stop}'
                    expected_bars = get(first, url + window)
                    expected_trades = get(first, trades_url + window + '&limit=1000')
                    self.assertEqual(expected_bars, get(second, url + window))
                    self.assertEqual(expected_trades, get(second, trades_url + window + '&limit=1000'))
                    self.assertEqual(get(first, '/fapi/v1/time'), get(second, '/fapi/v1/time'))
                    self.assertEqual(expected_bars[0], 200)
                    self.assertEqual(expected_trades[0], 200)
                    self.assertEqual(rows, json.loads(expected_bars[2]))
                    self.assertEqual(json.loads(get(first, url + window + '&limit=2')[2]), rows[:2])
                    self.assertEqual(json.loads(get(first, url + '&limit=2')[2]), rows[-2:])
                    trades = json.loads(expected_trades[2])
                    trade_ids = [trade['a'] for trade in trades]
                    self.assertEqual(trade_ids, sorted(set(trade_ids)))
                    for bar in rows:
                        self.assertLess(bar[6], clock.now_ms)
                        prices = [Decimal(trade['p']) for trade in trades if bar[0] <= trade['T'] <= bar[6]]
                        self.assertEqual((max(prices), min(prices), prices[-1]), tuple(map(Decimal, bar[2:5])))
                    page = json.loads(get(first, trades_url + window + '&limit=2')[2])
                    self.assertEqual(page, trades[:2])
                    page = json.loads(get(first, trades_url + f"&fromId={page[-1]['a'] + 1}&limit=2")[2])
                    self.assertEqual(page, trades[2:4])
                    boundary = rows[-1][6] + 1
                    self.assertEqual(json.loads(get(first, url + f'&startTime={boundary}')[2]), [])

            clock.set(DEMO_START + 8 * STEP)
            trades_url = '/fapi/v1/aggTrades?symbol=AUSENTEUSDT'
            bars_url = '/fapi/v1/klines?symbol=AUSENTEUSDT'
            gap = f'&startTime={DEMO_START + STEP}&endTime={DEMO_START + 2 * STEP - 1}'
            self.assertEqual(json.loads(get(first, trades_url + gap)[2]), [])
            self.assertEqual(json.loads(get(first, bars_url + gap)[2]), [])

            clock.advance(300 * STEP)
            trades_url = '/fapi/v1/aggTrades?symbol=EXPIRAUSDT'
            capped = json.loads(get(first, trades_url + f'&startTime={DEMO_START}&limit=2000')[2])
            self.assertEqual(len(capped), 1000)

    def test_demo_end_to_end(self):
        final = self.demo_walkthrough()
        with patch.dict('os.environ', {'https_proxy': 'http://outside.invalid:80'}):
            self.assertEqual(final, self.demo_walkthrough())

    def demo_walkthrough(self):
        clock = DemoClock(DEMO_START + 1000)
        with loopback_only(), running(make(clock=clock, scenario='todos')) as provider, tempfile.TemporaryDirectory() as directory:
            cfg = Config(api_base=f'http://127.0.0.1:{provider.server_port}', port=0,
                         track_hours=1, recovery_grace_hours=1, track_max=24, request_gap_ms=0, retries=0)
            store = Store(str(Path(directory) / 'demo.sqlite'))
            store.init()
            with BinanceClient(cfg, store, clock=clock, sleep=self.forbid_sleep) as client:
                scanner = Scanner(cfg, client, store)
                with running(make_server(cfg, scanner, store)) as app:
                    return self.verify_walkthrough(app, provider, scanner, clock)

    def forbid_sleep(self, seconds):
        self.fail(f'Espera real inesperada: {seconds}')

    def verify_walkthrough(self, app, provider, scanner, clock):
        episodes_path, results_path = '/api/episodes', '/api/results'

        def capture(path):
            status, _, raw = get(app, path)
            self.assertEqual(status, 200)
            self.assertEqual(json.loads(raw)['data_mode'], 'simulated')
            return raw

        def episodes():
            return {row['symbol']: row for row in json.loads(capture(episodes_path))['episodes']}

        def track_at(now_ms):
            clock.set(now_ms)
            scanner.track({}, scanner.client.now_ms())

        scanner.scan_once()
        opened = episodes()
        self.assertEqual(set(opened), set(DEMO_SCENARIOS.values()))
        self.assertTrue(all(row['category'] == 'en_curso' for row in opened.values()))

        clock.set(DEMO_START + STEP + 1000)
        with self.assertRaises(RateLimited):
            scanner.scan_once()
        pause_until = scanner.client.snapshot()['pause_until']
        self.assertGreaterEqual(pause_until, clock() + 181)
        self.assertLessEqual(pause_until, clock() + 185)
        requests = list(provider.requests)
        clock.advance(30_000)
        with self.assertRaises(RateLimited):
            scanner.scan_once()
        scanner.track({}, scanner.client.now_ms())
        self.assertEqual(list(provider.requests), requests)
        self.assertTrue(all(row['closed_ms'] is None for row in episodes().values()))

        track_at(DEMO_START + 5 * STEP + 1000)
        intermediate = episodes()
        self.assertGreater(len(provider.requests), len(requests))
        self.assertEqual(intermediate['RECUPERAUSDT']['category'], 'recuperando')
        self.assertEqual(intermediate['RECUPERAUSDT']['coverage']['reason'], 'candles_unavailable')
        self.assertEqual(intermediate['OBJETIVOUSDT']['category'], 'completado')
        self.assertEqual(intermediate['STOPUSDT']['result'], 'STOP')
        self.assertEqual(intermediate['OBJETIVOUSDT']['coverage']['initial']['terminal_reason'], 'short_page')

        track_at(DEMO_START + 7 * STEP + 1000)
        self.assertEqual(episodes()['RECUPERAUSDT']['category'], 'completado')
        track_at(DEMO_START + 25 * STEP + 1000)
        final = episodes()
        self.assertEqual(final['AUSENTEUSDT']['category'], 'no_verificable')
        self.assertEqual(final['AUSENTEUSDT']['terminal_cause'], 'recovery_deadline')
        for symbol in ('OBJETIVOUSDT', 'PAUSAUSDT', 'RECUPERAUSDT'):
            self.assertEqual(final[symbol]['category'], 'completado')
            self.assertIn(final[symbol]['result'], ('TP1', 'TP2', 'TP3'))
        self.assertEqual(final['STOPUSDT']['category'], 'completado')
        self.assertEqual(final['STOPUSDT']['result'], 'STOP')
        self.assertEqual(final['EXPIRAUSDT']['category'], 'completado')
        self.assertEqual(final['EXPIRAUSDT']['result'], 'EXPIRADA')
        results = capture(results_path)
        coverage = json.loads(results)['coverage']
        self.assertTrue(coverage['reconciled'])
        self.assertEqual((coverage['episodes'], coverage['completado'], coverage['no_verificable']), (6, 5, 1))
        return {'episodes.json': capture(episodes_path), 'results.json': results}


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--evidencia', required=True, type=Path)
    args = parser.parse_args()
    responses = DemoV4Tests().demo_walkthrough()
    args.evidencia.mkdir(parents=True, exist_ok=True)
    for name, raw in responses.items():
        (args.evidencia / name).write_bytes(raw + b'\n')
