"""Prueba la CLI y el contrato HTTP con bases sintéticas y WAL activo."""

from contextlib import closing
import json
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from protoradar.config import Config
from protoradar.server import make_server
from protoradar.storage import Store
from tests.test_demo_v4 import get, running
from tests.test_infra_regressions import StubScanner
from tools import respaldo


TOOL = Path(respaldo.__file__).resolve()
MARKET_MS = 1_800_000_000_000


class RespaldoV4Tests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)

    def cli(self, *args, succeeds=True):
        result = subprocess.run([sys.executable, str(TOOL), *map(str, args)],
                                capture_output=True, timeout=15)
        self.assertEqual(result.returncode, 0 if succeeds else 1, result.stderr)
        if succeeds:
            self.assertIn(b'PRAGMA integrity_check', result.stdout)
        return result

    def results(self, path):
        scanner = StubScanner()
        scanner.state['server_now_ms'] = MARKET_MS
        config = Config(port=0, api_base='http://127.0.0.1:18081')
        with running(make_server(config, scanner, Store(str(path)))) as server:
            status, _, data = get(server, '/api/results')
        self.assertEqual(status, 200)
        return json.loads(data)

    def insert(self, db, symbol):
        opened = MARKET_MS - 240_000
        db.execute('INSERT INTO outcomes(symbol,candle,entry,stop,risk,opened,'
                   'last_candle,closed,result,tp_hit,mfe_r,mae_r,score,payload) '
                   'VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)',
                   (symbol, opened, 100, 105, 5, opened, opened, opened + 1000,
                    'EXPIRADA', 0, 0.4, 0.2, 80,
                    json.dumps(dict(outcome_version=3, metric_valid=True,
                                    coverage_status='complete', coverage_pending=False))))

    def test_wal_copy_with_active_writer_then_restore_matches_results(self):
        origin = self.root / 'origen # datos.sqlite'
        backup = self.root / 'respaldo.sqlite'
        restored = self.root / 'restaurado.sqlite'
        Store(str(origin)).init()
        with closing(sqlite3.connect(origin)) as writer:
            writer.execute('PRAGMA wal_autocheckpoint=0')
            self.insert(writer, 'INCLUIDO')
            writer.commit()
            self.assertGreater(Path(str(origin) + '-wal').stat().st_size, 32)
            self.insert(writer, 'NO_CONFIRMADO')
            self.assertTrue(writer.in_transaction)
            self.cli('copiar', origin, backup)
            self.assertTrue(writer.in_transaction)
            self.cli('verificar', backup)
            self.cli('restaurar', backup, restored)
            expected = self.results(origin)
            self.assertEqual(expected['coverage']['episodes'], 1)
            self.assertEqual(expected['coverage']['completado'], 1)
            self.assertEqual(expected, self.results(backup))
            self.assertEqual(expected, self.results(restored))
            writer.commit()
            self.assertEqual(self.results(origin)['coverage']['episodes'], 2)
            self.assertEqual(expected, self.results(restored))
        self.assertFalse(Path(str(backup) + '-wal').exists())
        self.assertFalse(Path(str(restored) + '-wal').exists())

    def test_missing_corrupt_and_preexisting_paths_are_not_changed(self):
        missing = self.root / 'missing.sqlite'
        corrupt = self.root / 'corrupt.sqlite'
        corrupt.write_bytes(b'x' * 4096)
        backup = self.root / 'backup.sqlite'
        self.cli('verificar', corrupt, succeeds=False)
        self.cli('copiar', missing, backup, succeeds=False)
        self.cli('restaurar', corrupt, backup, succeeds=False)
        self.assertFalse(missing.exists())
        self.assertFalse(backup.exists())
        self.assertEqual(corrupt.read_bytes(), b'x' * 4096)
        source = self.root / 'source.sqlite'
        Store(str(source)).init()
        self.cli('copiar', source, backup)
        before = backup.read_bytes()
        self.cli('copiar', source, backup, succeeds=False)
        self.cli('restaurar', source, source, succeeds=False)
        self.cli('restaurar', backup, source, succeeds=False)
        self.assertEqual(backup.read_bytes(), before)
        self.cli('verificar', source)
        orphan = Path(str(missing) + '-wal')
        orphan.write_bytes(b'keep')
        self.cli('restaurar', backup, missing, succeeds=False)
        self.assertEqual(orphan.read_bytes(), b'keep')
        self.assertFalse(missing.exists())
        self.assertFalse(list(self.root.glob('.respaldo-*')))

    def test_destination_created_during_publication_is_not_overwritten(self):
        source = self.root / 'source.sqlite'
        target = self.root / 'target.sqlite'
        Store(str(source)).init()
        publish = respaldo.os.link

        def concurrent_create(snapshot, destination):
            target.write_bytes(b'otra copia')
            publish(snapshot, destination)

        with patch.object(respaldo.os, 'link', side_effect=concurrent_create):
            with self.assertRaises(FileExistsError):
                respaldo.copiar(source, target)
        self.assertEqual(target.read_bytes(), b'otra copia')
        self.assertFalse(list(self.root.glob('.respaldo-*')))

