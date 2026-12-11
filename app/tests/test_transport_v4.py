"""Contrato RDR-007: reconexión GET local, sin tráfico externo."""
from __future__ import annotations

import json
import os
import socket
import threading
import time
import unittest
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from unittest.mock import patch

from protoradar.binance import ApiError, BinanceClient, RateLimited
from protoradar.config import Config


@contextmanager
def endpoint(close_requests=(), idle_close_after=None):
    received = []
    idle_closed = threading.Event()

    class Handler(BaseHTTPRequestHandler):
        protocol_version = 'HTTP/1.1'

        def log_message(self, *_):
            pass

        def handle(self):
            try:
                super().handle()
            except (ConnectionResetError, BrokenPipeError):
                pass

        def do_GET(self):
            number = len(received) + 1
            received.append((number, self.client_address[1], self.path))
            if number in close_requests:
                self.connection.shutdown(socket.SHUT_RDWR)
                self.connection.close()
                self.close_connection = True
                return
            body = json.dumps({'n': number}).encode()
            self.send_response(200)
            self.send_header('Content-Type', 'application/json')
            self.send_header('Content-Length', str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            self.wfile.flush()
            if idle_close_after and number == idle_close_after[0]:
                # El servidor deja de esperar datos en este socket tras el
                # tiempo de inactividad y lo cierra en su ciclo HTTP/1.1.
                self.connection.settimeout(idle_close_after[1])
                original_finish = self.finish

                def finish_after_idle():
                    try:
                        original_finish()
                    finally:
                        idle_closed.set()

                self.finish = finish_after_idle

    server = ThreadingHTTPServer(('127.0.0.1', 0), Handler)
    worker = threading.Thread(target=server.serve_forever, daemon=True)
    worker.start()
    try:
        yield f'http://127.0.0.1:{server.server_port}', received, idle_closed
    finally:
        server.shutdown()
        server.server_close()
        worker.join(timeout=2)


class TransportReconnectV4Tests(unittest.TestCase):
    def setUp(self):
        self.env = patch.dict(os.environ, {}, clear=True)
        self.env.start()
        self.addCleanup(self.env.stop)

    def client(self, base, retries=0):
        client = BinanceClient(Config(api_base=base, retries=retries, request_gap_ms=0),
                                sleep=lambda _: None)
        self.addCleanup(client.close)
        return client

    def test_reused_socket_is_resent_once_with_retries_zero_and_two(self):
        for retries in (0, 2):
            with self.subTest(retries=retries), endpoint(close_requests=(3,)) as (base, received, _):
                client = self.client(base, retries)
                self.assertEqual(client.get('/x')['n'], 1)
                self.assertEqual(client.get('/x')['n'], 2)
                result = client.get('/x')['n']
                self.assertEqual(result, 4, f'received={received!r}, state={client.snapshot()!r}')
                self.assertEqual(client.get('/x')['n'], 5)
                state = client.snapshot()
                self.assertEqual(state['api_requests'], 5)
                self.assertEqual(state['api_errors'], 0)
                self.assertEqual(state['transport_reconnects'], 1)
                self.assertEqual(len(received), 5)

    def test_idle_close_after_second_request_recovers_with_retries_zero_and_two(self):
        for retries in (0, 2):
            with self.subTest(retries=retries), endpoint(idle_close_after=(2, 1)) as (base, received, idle_closed):
                client = self.client(base, retries)
                self.assertEqual(client.get('/x')['n'], 1)
                self.assertEqual(client.get('/x')['n'], 2)
                self.assertTrue(idle_closed.wait(timeout=3))
                time.sleep(1)
                self.assertEqual(client.get('/x')['n'], 3)
                self.assertEqual(client.get('/x')['n'], 4)
                state = client.snapshot()
                self.assertEqual(state['api_requests'], 5)
                self.assertEqual(state['api_errors'], 0)
                self.assertEqual(state['transport_reconnects'], 1)
                self.assertEqual(len(received), 4)

    def test_new_connection_failure_is_not_resent_inside_transport(self):
        with endpoint(close_requests=(1, 2, 3)) as (base, received, _):
            client = self.client(base, retries=0)
            with self.assertRaises(ApiError):
                client.get('/x')
            self.assertEqual(len(received), 1)

    def test_only_one_transparent_resend(self):
        with endpoint(close_requests=(2, 3, 4)) as (base, received, _):
            client = self.client(base, retries=0)
            client.get('/x')
            with self.assertRaises(ApiError):
                client.get('/x')
            self.assertEqual(len(received), 3)
            self.assertEqual(client.snapshot()['api_errors'], 1)

    def test_pause_prevents_request_and_resend(self):
        with endpoint() as (base, received, _):
            client = self.client(base)
            client._pause(60, 'prueba')
            with self.assertRaises(RateLimited):
                client.get('/x')
            self.assertEqual(received, [])

    def test_resend_counts_against_weight_and_data_request_quota(self):
        with endpoint(close_requests=(2,)) as (base, received, _):
            client = self.client(base)
            client.get('/fapi/v1/klines')
            self.assertEqual(client.get('/fapi/v1/klines'), {'n': 3})
            state = client.snapshot()
            self.assertEqual(state['api_requests'], 3)
            self.assertEqual(state['api_errors'], 0)
            self.assertEqual(state['used_weight_1m'], 15)
            self.assertTrue(state['weight_estimated'])
            self.assertEqual(len(received), 3)

        with endpoint(close_requests=(2,)) as (base, received, _):
            client = self.client(base)
            client.get('/futures/data/openInterestHist')
            client.get('/futures/data/openInterestHist')
            state = client.snapshot()
            self.assertEqual(state['api_requests'], 3)
            self.assertEqual(state['data_requests_5m'], 3)
            self.assertEqual(state['api_errors'], 0)
            self.assertEqual(len(received), 3)


if __name__ == '__main__':
    unittest.main()
