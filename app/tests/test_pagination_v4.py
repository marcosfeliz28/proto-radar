"""Finite, resumable initial coverage with an in-memory provider only."""
import hashlib
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from protoradar.config import Config
from protoradar.scanner import Scanner
from protoradar.storage import Store
from protoradar.tracker import advance, new_outcome
from tests.test_scanner_v32 import BASE, STEP, MemoryClient


class PaginationV4Tests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.path = str(Path(self.temp.name) / 'radar.sqlite')
        self.store = Store(self.path)
        self.store.init()
        self.opened = BASE + 1_000
        self.now = BASE + STEP + 1

    def tearDown(self):
        self.temp.cleanup()

    def trades(self, count, decisive=None):
        width = STEP - 1_002
        return [dict(a=i + 1, T=self.opened + i * width // max(1, count),
                     p='106' if decisive == ('STOP', i + 1) else
                       '84' if decisive == ('TP3', i + 1) else '100')
                for i in range(count)]

    def start(self, trades, *, config=None, client=None):
        self.store.open_outcome(self.row())
        client = client or MemoryClient(self.now, trades={'TESTUSDT': trades})
        return Scanner(config or Config(), client, self.store)

    def row(self):
        return dict(symbol='TESTUSDT', candle=BASE - 1,
            observed=self.opened, status='CONFIRMACION TECNICA', score=90,
            live=100.0, stop=105.0, targets=[95.0, 90.0, 85.0],
            cost_pct=.14, rr_target=2)

    def run_pages(self, scanner, restart=False):
        sizes = []
        flat_bars = [[BASE + (i + 1) * STEP, '100', '100', '100', '100',
                      '1', BASE + (i + 2) * STEP - 1] for i in range(100)]
        for _ in range(40):
            before = len(scanner.client.calls)
            scanner.track({'TESTUSDT': flat_bars}, scanner.client.now_ms())
            sizes.append(len(json.dumps(self.store.outcomes()[0]).encode()))
            self.assertLessEqual(len(scanner.client.calls) - before, 2)
            packet = self.store.outcomes()[0].get('entry_coverage', {})
            self.assertNotIn('trades', packet)
            if packet.get('complete') or self.store.outcomes()[0]['closed'] is not None:
                break
            scanner.client.timestamp += 60_000
            if restart:
                self.store = Store(self.path)
                scanner = Scanner(scanner.cfg, scanner.client, self.store)
        else:
            self.fail('pagination did not finish')
        return scanner, sizes

    @staticmethod
    def digest(trades):
        value = ''
        for trade in trades:
            value = hashlib.sha256((value + f"|{trade['a']}:{trade['T']}:{trade['p']}").encode()).hexdigest()
        return value

    def test_invalid_risk_closes_before_requesting_initial_trades(self):
        for stop in (100.0, 99.0):
            with self.subTest(stop=stop):
                store = Store(str(Path(self.temp.name) / f'{stop}.sqlite'))
                store.init()
                store.open_outcome(dict(self.row(), stop=stop))
                client = MemoryClient(self.now, trades={'TESTUSDT': self.trades(50)})
                scanner = Scanner(Config(), client, store)

                for minute in range(3):
                    client.timestamp = self.now + minute * 60_000
                    scanner.track({}, client.timestamp)

                outcome = store.outcomes()[0]
                self.assertEqual(outcome['result'], 'INVALIDA')
                self.assertEqual(outcome['closed'], self.now)
                self.assertFalse(outcome['metric_valid'])
                self.assertEqual(client.calls, [])

    def test_arithmetic_error_does_not_commit_a_partial_page(self):
        trades = self.trades(50)
        scanner = self.start(trades)

        def fail_during_page(outcome, packet, *args):
            packet['trade_count'] = 1
            outcome['mfe_r'] = 9
            raise ZeroDivisionError

        with patch('protoradar.scanner.consume_entry_page', side_effect=fail_during_page):
            scanner.track({}, self.now)

        outcome = self.store.outcomes()[0]
        self.assertIsNone(outcome['closed'])
        self.assertEqual(outcome['coverage_reason'], 'provider_data_error')
        self.assertEqual(outcome['mfe_r'], 0)
        self.assertEqual((outcome.get('entry_coverage') or {}).get('trade_count', 0), 0)

        scanner.client.timestamp += 60_000
        scanner.track({}, scanner.client.timestamp)
        self.assertEqual(self.store.outcomes()[0]['entry_coverage']['digest'],
                         self.digest(trades))

    def test_boundaries_and_compact_digest(self):
        for count, pages, terminal in ((19_999, 20, 'short_page'),
                                       (20_000, 21, 'empty_page'),
                                       (20_001, 21, 'short_page'),
                                       (60_000, 61, 'empty_page')):
            with self.subTest(count=count):
                self.store = Store(str(Path(self.temp.name) / f'{count}.sqlite'))
                self.store.init()
                trades = self.trades(count)
                scanner = self.start(trades)
                scanner, sizes = self.run_pages(scanner)
                o = self.store.outcomes()[0]
                packet = o['entry_coverage']
                self.assertEqual((packet['page_count'], packet['trade_count'],
                                  packet['terminal_reason']), (pages, count, terminal))
                self.assertTrue(o['metric_valid'])
                reference = new_outcome(self.row())
                advance(reference, flat_bars := [[BASE + (i + 1) * STEP, '100',
                    '100', '100', '100', '1', BASE + (i + 2) * STEP - 1]
                    for i in range(100)], initial_coverage=dict(
                    start_ms=self.opened, end_ms=BASE + STEP - 1,
                    asof_ms=scanner.client.now_ms(), complete=True, terminal_reason=terminal,
                    trades=trades, page_count=pages), now_ms=scanner.client.now_ms())
                self.assertEqual((o['result'], o['mfe_r'], o['mae_r'], o['tp_hit']),
                                 (reference['result'], reference['mfe_r'],
                                  reference['mae_r'], reference['tp_hit']))
                self.assertEqual(packet['digest'], self.digest(trades))
                self.assertLess(max(sizes), 8_192)

    def test_restart_has_exact_cursor_and_digest(self):
        trades = self.trades(20_001)
        scanner = self.start(trades)
        scanner, _ = self.run_pages(scanner, restart=True)
        packet = self.store.outcomes()[0]['entry_coverage']
        self.assertEqual(packet['trade_count'], 20_001)
        self.assertEqual(packet['digest'], self.digest(trades))
        ids = [params['fromId'] for path, params in scanner.client.calls if 'fromId' in params]
        self.assertEqual(ids, list(range(1001, 20_002, 1000)))

    def test_cycle_budget_one_limits_each_pass(self):
        scanner = self.start(self.trades(2_001), config=Config(track_max=1))
        for expected in (1, 2, 3):
            scanner.track({}, scanner.client.now_ms())
            self.assertEqual(len(scanner.client.calls), expected)
        self.assertEqual(self.store.outcomes()[0]['entry_coverage']['trade_count'], 2_001)

    def test_pause_on_page_seven_retries_same_cursor(self):
        trades = self.trades(8_001)
        client = MemoryClient(self.now, trades={'TESTUSDT': trades})
        client.pause_on_call = 7
        scanner = self.start(trades, client=client)
        for _ in range(4):
            scanner.track({}, client.now_ms())
        self.assertEqual(self.store.outcomes()[0]['entry_coverage']['trade_count'], 6_000)
        self.assertEqual(client.calls[6][1]['fromId'], 6001)
        client.pause_until = 0
        scanner.track({}, client.now_ms())
        scanner.track({}, client.now_ms())
        self.assertEqual(client.calls[7][1]['fromId'], 6001)
        self.assertEqual(self.store.outcomes()[0]['entry_coverage']['trade_count'], 8_001)

    def test_early_stop_and_tp3_match_reference(self):
        for kind in ('STOP', 'TP3'):
            with self.subTest(kind=kind):
                self.store = Store(str(Path(self.temp.name) / f'{kind}.sqlite'))
                self.store.init()
                trades = self.trades(50_000, (kind, 3_500))
                scanner = self.start(trades)
                scanner, _ = self.run_pages(scanner)
                o = self.store.outcomes()[0]
                self.assertEqual(o['result'], kind)
                self.assertEqual(o['closed'], trades[3_499]['T'])
                self.assertEqual(o['entry_coverage']['terminal_reason'], 'outcome_decided')
                self.assertLessEqual(len(scanner.client.calls), 4)
                self.assertTrue(o['metric_valid'])
                reference = new_outcome(self.row())
                advance(reference, [], self.now, initial_coverage=dict(
                    start_ms=self.opened, end_ms=BASE + STEP - 1,
                    asof_ms=self.now, complete=True, terminal_reason='short_page',
                    trades=trades, page_count=50))
                self.assertEqual((o['result'], o['closed'], o['mfe_r'], o['mae_r'],
                                  o['gross_r'], o['net_r']),
                                 (reference['result'], reference['closed'], reference['mfe_r'],
                                  reference['mae_r'], reference['gross_r'], reference['net_r']))

    def test_ceiling_closes_on_twentieth_page(self):
        scanner = self.start(self.trades(25_500), config=Config(track_trade_page_ceiling=20))
        scanner, _ = self.run_pages(scanner)
        o = self.store.outcomes()[0]
        self.assertEqual(o['terminal_cause'], 'initial_page_ceiling')
        self.assertEqual(o['entry_coverage']['page_count'], 20)
        self.assertEqual(len(scanner.client.calls), 20)
        self.assertEqual(self.store.count_open(), 0)

    def test_gap_keeps_cursor_then_deadline_closes(self):
        trades = self.trades(5_100)
        trades[4_000]['a'] += 1
        scanner = self.start(trades)
        for _ in range(3):
            scanner.track({}, scanner.client.now_ms())
        o = self.store.outcomes()[0]
        self.assertEqual((o['entry_coverage']['trade_count'], o['entry_coverage']['next_id']), (4_000, 4_001))
        self.assertEqual(scanner.client.calls[-1][1]['fromId'], 4_001)
        scanner.client.timestamp = o['recovery_deadline_ms']
        scanner.track({}, scanner.client.now_ms())
        self.assertEqual(self.store.outcomes()[0]['terminal_cause'], 'recovery_deadline')

    def test_legacy_checkpoint_replayed_without_raw_trades(self):
        trades = self.trades(3_500)
        scanner = self.start(trades, config=Config(track_max=0))
        o = self.store.outcomes()[0]
        o['entry_coverage'] = dict(start_ms=self.opened, end_ms=BASE + STEP - 1,
             asof_ms=self.now, complete=False, trades=trades[:3_000], page_count=3,
             next_id=3_001)
        self.store.update_outcome(o)
        scanner.cfg = Config()
        scanner.track({}, scanner.client.now_ms())
        packet = self.store.outcomes()[0]['entry_coverage']
        self.assertEqual((packet['trade_count'], packet['page_count']), (3_500, 4))
        self.assertEqual(packet['digest'], self.digest(trades))
        self.assertNotIn('trades', packet)
        self.assertEqual(scanner.client.calls[0][1]['fromId'], 3_001)

    def test_obsolete_environment_value_is_ignored(self):
        cfg = Config.from_env({'TRACK_TRADE_PAGES': '1'})
        self.assertEqual(cfg.track_trade_page_ceiling, 500)
        self.assertTrue(any('TRACK_TRADE_PAGES' in warning for warning in cfg.warnings))


if __name__ == '__main__':
    unittest.main()
