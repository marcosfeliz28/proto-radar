"""Recuperación finita mediante el escáner, un proveedor falso y un reloj fijo."""
from contextlib import closing
import json
from pathlib import Path
import sqlite3
import tempfile
import unittest
from unittest.mock import patch

from protoradar.config import Config, ConfigError
from protoradar.notify import outcome_message
from protoradar.scanner import Scanner
from protoradar.storage import Store
from tests.test_scanner_v32 import BASE, STEP, MemoryClient, bars
from tests.test_tracking_v32 import row

MINUTE = 60_000
HOUR = 60 * MINUTE
GRACE = 6 * HOUR
RECOVERY_FIELDS = ('market_deadline_ms', 'recovery_grace_ms', 'recovery_deadline_ms',
                   'initial_source_limit_ms', 'recovery_source', 'strategy_version',
                   'recovery_attempts', 'next_retry_ms', 'last_attempt_ms', 'last_progress_ms')


class RecoveryTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.path = Path(self.directory.name) / 'radar.sqlite'
        self.store = Store(str(self.path))
        self.store.init()
        self.cfg = Config(track_hours=1, recovery_grace_hours=6)
        self.bars = bars(BASE, 12)
        # TP1 ocurre antes del hueco, por lo que hay métricas parciales que conservar.
        self.bars[0][3] = '94'
        self.client = MemoryClient(BASE, candles={'TEST': self.bars[:2] + self.bars[3:]})
        self.radar = Scanner(self.cfg, self.client, self.store)

    def open(self, symbol='TEST', **overrides):
        defaults = dict(track_hours=self.cfg.track_hours,
                        recovery_grace_hours=self.cfg.recovery_grace_hours)
        defaults.update(overrides)
        return self.store.open_outcome(row(symbol, **defaults))

    def passed(self, elapsed, cache=None):
        self.client.timestamp = BASE + elapsed
        return self.radar.track({} if cache is None else cache, self.client.now_ms())

    def outcome(self, symbol='TEST'):
        return next(o for o in self.store.outcomes() if o['symbol'] == symbol)

    def reopen(self, **config):
        self.store = Store(str(self.path))
        self.store.init()
        self.cfg = self.cfg.with_overrides(**config)
        self.radar = Scanner(self.cfg, self.client, self.store)

    def test_gap_at_80_hours_closes_at_seven_and_releases_symbol(self):
        self.assertTrue(self.open())
        self.assertFalse(self.open(offset=STEP))
        for hour in range(81):
            with self.subTest(hour=hour):
                self.assertEqual(self.passed(hour * HOUR), int(hour < 7))
        result = self.outcome()
        self.assertEqual(result['closed'], BASE + 7 * HOUR)
        self.assertEqual(result['result'], 'DATOS_INCOMPLETOS')
        self.assertEqual(result['terminal_cause'], 'recovery_deadline')
        self.assertEqual(result['coverage_reason'], 'candles_unavailable')
        self.assertEqual(result['coverage_status'], 'unverifiable')
        self.assertFalse(result['metric_valid'])
        self.assertLessEqual(len(self.client.calls), 10)
        for key in ('exit_price', 'gross_r', 'net_r', 'realized_r_tp1', 'mfe_r', 'mae_r',
                    'tp_hit', 'policy_results', 'coverage_through_ms',
                    'tp1_exit_price', 'tp1_closed', 'tp1_result'):
            self.assertIsNone(result[key], key)
        partial = result['partial_observation']
        self.assertEqual(partial['coverage_through_ms'], BASE + 2 * STEP - 1)
        self.assertEqual(partial['tp_hit'], 1)
        self.assertAlmostEqual(partial['mfe_r'], 1.2)
        self.assertAlmostEqual(partial['policy_results']['tp1']['net_r'], .972)
        self.assertEqual(self.store.stats()['metric_eligible'], 0)
        self.assertTrue(self.open(offset=80 * HOUR))

    def test_sixty_second_passes_use_exponential_backoff(self):
        self.assertTrue(self.open())
        times = []
        for minute in range(7 * 60 + 1):
            elapsed = minute * MINUTE
            previous = len(self.client.calls)
            self.passed(elapsed)
            if elapsed >= 3 * STEP and len(self.client.calls) > previous:
                times.append(minute)
        self.assertEqual(times[-1], 7 * 60)
        gaps = [later - earlier for earlier, later in zip(times, times[1:])]
        self.assertEqual(gaps[:6], [1, 2, 4, 8, 16, 30])
        self.assertTrue(all(gap == 30 for gap in gaps[6:-1]))
        self.assertLessEqual(len(self.client.calls), 30)
        self.assertEqual(self.outcome()['closed'], BASE + 7 * HOUR)

    def test_restart_keeps_backoff_and_original_grace(self):
        self.assertTrue(self.open())
        self.passed(HOUR)
        self.passed(HOUR + MINUTE)
        self.passed(HOUR + 2 * MINUTE)
        old = self.outcome()
        self.assertGreaterEqual(old['recovery_attempts'], 2)
        self.assertEqual(old['recovery_deadline_ms'], BASE + HOUR + GRACE)
        calls = len(self.client.calls)
        self.reopen(recovery_grace_hours=72)
        self.passed(old['next_retry_ms'] - BASE - 1)
        persisted = self.outcome()
        self.assertEqual(len(self.client.calls), calls)
        self.assertEqual({k: persisted[k] for k in RECOVERY_FIELDS},
                         {k: old[k] for k in RECOVERY_FIELDS})

    def test_rate_limit_stops_all_requests_and_defers_terminal_attempt(self):
        self.assertTrue(self.open())
        self.passed(HOUR)
        self.passed(HOUR + MINUTE)
        old = self.outcome()
        self.assertGreater(old['recovery_attempts'], 0)
        self.assertTrue(self.open(symbol='OTHER', offset=STEP))
        self.reopen()
        self.client.pause_on_call = len(self.client.calls) + 1
        self.passed(7 * HOUR)
        self.assertEqual(len(self.client.calls), self.client.pause_on_call)
        self.assertEqual(self.client.calls[-1][1]['symbol'], 'TEST')
        self.passed(7 * HOUR + MINUTE)
        self.assertEqual(len(self.client.calls), self.client.pause_on_call)
        for key in ('recovery_attempts', 'next_retry_ms', 'last_attempt_ms'):
            self.assertEqual(self.outcome()[key], old[key])
        self.assertIsNone(self.outcome()['closed'])
        self.assertEqual(self.outcome()['coverage_reason'], 'api_pause')
        self.passed(7 * HOUR + 2 * MINUTE)
        self.assertEqual(self.outcome()['terminal_cause'], 'recovery_deadline')
        self.assertEqual(self.outcome()['closed'], BASE + 7 * HOUR + 2 * MINUTE)

    def test_no_budget_does_not_close_or_count_an_attempt(self):
        self.assertTrue(self.open())
        self.reopen(track_max=0)
        self.passed(7 * HOUR)
        self.assertIsNone(self.outcome()['closed'])
        self.assertEqual(self.outcome()['coverage_reason'], 'request_budget')
        self.assertEqual(self.outcome()['recovery_attempts'], 0)
        self.assertEqual(self.client.calls, [])

    def test_late_recovery_uses_only_candles_within_market_horizon(self):
        self.cfg = self.cfg.with_overrides(track_hours=24)
        self.radar.cfg = self.cfg
        self.assertTrue(self.open())
        source = bars(BASE, 480)
        source[288][3] = '84'
        self.client.candles['TEST'] = source
        self.assertEqual(self.passed(2 * HOUR), 1)
        self.assertEqual(self.passed(40 * HOUR), 0)
        result = self.outcome()
        boundary = BASE + 24 * HOUR - 1
        self.assertEqual(result['result'], 'EXPIRADA')
        self.assertEqual(result['expiry_boundary_ms'], boundary)
        self.assertEqual(result['last_candle'], boundary)
        self.assertEqual(result['closed'], boundary)
        self.assertEqual(result['tp_hit'], 0)
        self.assertTrue(result['metric_valid'])
        self.assertEqual(self.client.calls[-1][1]['endTime'], boundary)

    def test_gap_filled_after_three_attempts_resets_retry_state(self):
        self.assertTrue(self.open())
        self.passed(HOUR)
        for minutes in (1, 2, 4):
            self.passed(HOUR + minutes * MINUTE)
        waiting = self.outcome()
        self.assertEqual(waiting['recovery_attempts'], 3)
        self.client.candles['TEST'] = self.bars
        self.passed(waiting['next_retry_ms'] - BASE)
        result = self.outcome()
        self.assertTrue(result['metric_valid'])
        self.assertEqual(result['result'], 'TP1')
        self.assertEqual(result['recovery_attempts'], 0)
        self.assertIsNone(result['next_retry_ms'])
        self.assertEqual(result['last_progress_ms'], waiting['next_retry_ms'])

    def test_cached_gap_is_filled_even_before_next_retry(self):
        self.assertTrue(self.open())
        self.passed(HOUR)
        self.passed(HOUR + MINUTE)
        waiting = self.outcome()
        calls = len(self.client.calls)
        self.assertEqual(self.passed(waiting['next_retry_ms'] - BASE - 1,
                                     {'TEST': self.bars[2:]}), 0)
        self.assertEqual(len(self.client.calls), calls)
        self.assertTrue(self.outcome()['metric_valid'])
        self.assertEqual(self.outcome()['recovery_attempts'], 0)

    def test_source_limit_is_immediate_and_distinct(self):
        self.assertTrue(self.open(offset=MINUTE))
        self.passed(48 * HOUR + MINUTE + 1)
        result = self.outcome()
        self.assertEqual(result['closed'], BASE + 48 * HOUR + MINUTE + 1)
        self.assertEqual(result['terminal_cause'], 'initial_source_limit')
        self.assertEqual(result['coverage_reason'], 'trade_history_unavailable')
        self.assertEqual(self.client.calls, [])

    def test_invalid_persisted_initial_proof_cannot_survive_the_source_limit(self):
        self.assertTrue(self.open(offset=MINUTE))
        item = self.outcome()
        item['entry_coverage'] = dict(start_ms=item['opened'], end_ms=BASE + STEP - 1,
                                    asof_ms=BASE + STEP, complete=True, trades=[])
        self.store.update_outcome(item)
        self.passed(48 * HOUR + MINUTE + 1)
        result = self.outcome()
        self.assertEqual(result['terminal_cause'], 'initial_source_limit')
        self.assertEqual(result['coverage_reason'], 'initial_terminal_proof_missing')
        self.assertEqual(self.client.calls, [])

    def test_notification_names_cause_with_no_performance_figures(self):
        self.assertTrue(self.open())
        self.passed(HOUR)
        self.passed(7 * HOUR)
        message = outcome_message(self.outcome())
        self.assertIn('no verificable', message)
        self.assertIn('recovery_deadline', message)
        for absent in ('1.20R', 'MFE', 'MAE'):
            self.assertNotIn(absent, message)

    def test_opening_records_model_and_validates_config_bounds(self):
        self.assertTrue(self.open())
        result = self.outcome()
        self.assertEqual(result['outcome_version'], 3)
        self.assertEqual(result['tracking_model_version'], 4)
        self.assertEqual(result['strategy_version'], 'short-pump-1')
        self.assertEqual(result['market_deadline_ms'], BASE + HOUR)
        self.assertEqual(result['initial_source_limit_ms'], BASE + 48 * HOUR)
        self.assertEqual(result['recovery_deadline_ms'], BASE + HOUR + GRACE)
        self.assertEqual(Config.from_env({'RECOVERY_GRACE_HOURS': '72'}).recovery_grace_hours, 72)
        self.assertEqual(Config.from_env({'RECOVERY_GRACE_HOURS': '1'}).recovery_grace_hours, 1)
        for invalid in ('0', '73', '6.5'):
            with self.subTest(invalid=invalid), self.assertRaises(ConfigError):
                Config.from_env({'RECOVERY_GRACE_HOURS': invalid})

    def test_scan_freezes_deadlines_even_if_restarted_before_first_tracking_pass(self):
        self.client.tickers = [{'symbol': 'TEST'}]
        self.radar.symbols = {'TEST': {}}
        self.radar.symbols_at = self.client.clock()
        with patch.object(self.radar, 'pick', return_value=['TEST']), \
                patch.object(self.radar, 'analyze_symbol', return_value=row('TEST')), \
                patch.object(self.radar, 'track', return_value=1):
            self.radar.scan_once()

        persisted = self.outcome()
        self.assertEqual(persisted['market_deadline_ms'], BASE + HOUR)
        self.assertEqual(persisted['recovery_deadline_ms'], BASE + HOUR + GRACE)
        self.assertEqual(persisted['recovery_source'], 'signal')
        self.reopen(track_hours=24, recovery_grace_hours=72)
        self.passed(0)
        after_restart = self.outcome()
        self.assertEqual(after_restart['market_deadline_ms'], persisted['market_deadline_ms'])
        self.assertEqual(after_restart['recovery_deadline_ms'], persisted['recovery_deadline_ms'])

    def test_migration_preserves_closed_payload_and_backups_wal_once(self):
        self.assertTrue(self.open())
        self.assertTrue(self.open(symbol='CLOSED'))
        with closing(sqlite3.connect(self.path)) as keeper:
            with keeper:
                for symbol, payload in keeper.execute('SELECT symbol,payload FROM outcomes').fetchall():
                    legacy = json.loads(payload)
                    for field in RECOVERY_FIELDS:
                        legacy.pop(field)
                    legacy['tracking_model_version'] = 3
                    if symbol == 'CLOSED':
                        legacy.update(closed=BASE + STEP - 1, result='STOP')
                        closed_payload = json.dumps(legacy, indent=3)
                    keeper.execute('UPDATE outcomes SET closed=?,result=?,payload=? WHERE symbol=?',
                                   (legacy['closed'], legacy['result'],
                                    closed_payload if symbol == 'CLOSED' else json.dumps(legacy), symbol))
                keeper.execute('PRAGMA user_version=3')
            self.assertTrue(Path(f'{self.path}-wal').exists())
            self.reopen(recovery_grace_hours=12)
        backup = Path(f'{self.path}.v3.bak')
        self.assertTrue(backup.is_file())
        before = backup.stat()
        with closing(sqlite3.connect(backup)) as db:
            self.assertEqual(db.execute('PRAGMA user_version').fetchone()[0], 3)
            self.assertEqual(db.execute('SELECT payload FROM outcomes WHERE symbol=?',
                                        ('CLOSED',)).fetchone()[0], closed_payload)
        self.passed(0)
        with self.store.connect() as db:
            self.assertEqual(db.execute('PRAGMA user_version').fetchone()[0], 4)
            self.assertEqual(db.execute('SELECT payload FROM outcomes WHERE symbol=?',
                                        ('CLOSED',)).fetchone()[0], closed_payload)
        migrated = self.outcome()
        self.assertEqual(migrated['recovery_source'], 'migration_v4')
        self.assertEqual(migrated['tracking_model_version'], 4)
        self.assertIsNone(migrated['strategy_version'])
        self.assertEqual(migrated['market_deadline_ms'], BASE + HOUR)
        self.assertEqual(migrated['recovery_grace_ms'], 12 * HOUR)
        self.assertEqual(migrated['recovery_deadline_ms'], BASE + 13 * HOUR)
        self.reopen()
        self.assertEqual((backup.stat().st_ino, backup.stat().st_mtime_ns),
                         (before.st_ino, before.st_mtime_ns))


if __name__ == '__main__':
    unittest.main()
