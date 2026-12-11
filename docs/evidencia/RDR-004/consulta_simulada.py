"""Consulta ambas rutas con el Binance simulado, solo en localhost.

Ejecutar desde app/: python ../docs/evidencia/RDR-004/consulta_simulada.py
"""
import json
import sys
import tempfile
import threading
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / 'app'))

from protoradar.binance import BinanceClient
from protoradar.config import Config
from protoradar.scanner import Scanner
from protoradar.server import make_server
from protoradar.storage import Store
from tests import fake_binance


class SilentTelegram:
    def send(self, _message):
        return True


def main():
    fake = fake_binance.make()
    fake_thread = threading.Thread(target=fake.serve_forever, daemon=True)
    fake_thread.start()
    try:
        with tempfile.TemporaryDirectory() as directory:
            cfg = Config(port=0, db_path=str(Path(directory) / 'radar.sqlite'),
                         api_base=f'http://127.0.0.1:{fake.server_port}',
                         request_gap_ms=0, retries=0)
            store = Store(cfg.db_path)
            store.init()
            scanner = Scanner(cfg, BinanceClient(cfg, store), store, SilentTelegram())
            scanner.scan_once()
            server = make_server(cfg, scanner, store)
            server_thread = threading.Thread(target=server.serve_forever, daemon=True)
            server_thread.start()
            try:
                base = f'http://127.0.0.1:{server.server_port}'
                responses = {}
                for route in ('episodes', 'results'):
                    with urllib.request.urlopen(f'{base}/api/{route}', timeout=10) as response:
                        responses[f'/api/{route}'] = json.load(response)
                print(json.dumps(responses, ensure_ascii=False, indent=2, allow_nan=False))
            finally:
                server.shutdown()
                server.server_close()
                server_thread.join(timeout=2)
    finally:
        fake.shutdown()
        fake.server_close()
        fake_thread.join(timeout=2)


if __name__ == '__main__':
    sys.exit(main())
