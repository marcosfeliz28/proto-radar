"""Contrato de episodios y resultados con datos sintéticos, sin proveedor externo."""
from __future__ import annotations

import http.client
import json
import tempfile
import threading
import time
import unittest
from pathlib import Path

from protoradar.config import Config
from protoradar.server import make_server
from protoradar.storage import Store
from tests.test_infra_regressions import StubScanner


class ResultsV4Tests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.store = Store(str(Path(self.directory.name) / 'radar.sqlite'))
        self.store.init()
        self.now = int(time.time() * 1000)
        self.cfg = Config(port=0, api_base='http://127.0.0.1:18081')

    def add(self, symbol, opened, *, closed=None, metric_valid=True, **extra):
        candle = opened // 300_000 * 300_000
        values = dict(symbol=symbol, candle=candle, entry=100, stop=105, risk=5,
                      opened=opened, last_candle=candle, closed=closed,
                      result='EXPIRADA' if closed is not None else None,
                      tp_hit=0, mfe_r=0.4, mae_r=0.2, score=80,
                      outcome_version=3, metric_valid=metric_valid,
                      coverage_status='complete' if metric_valid else 'unverifiable',
                      coverage_pending=False, coverage_through_ms=opened,
                      market_deadline_ms=opened + 3_600_000,
                      recovery_deadline_ms=opened + 25_200_000,
                      initial_coverage_done=True, recovery_attempts=0,
                      strategy_version='short-pump-1', rr_target=2,
                      cost_pct=0.14, track_hours=24, targets=[95, 90, 85],
                      policy_results={}, ambiguous=False)
        values.update(extra)
        fields = ('symbol', 'candle', 'entry', 'stop', 'risk', 'opened', 'last_candle',
                  'closed', 'result', 'tp_hit', 'mfe_r', 'mae_r', 'score')
        with self.store.connect() as db:
            db.execute('INSERT INTO outcomes(' + ','.join(fields) + ',payload) VALUES('
                       + ','.join('?' for _ in range(len(fields) + 1)) + ')',
                       [values.get(name) for name in fields] + [json.dumps(values)])
        return values

    def request(self, path, market_ms=None):
        scanner = StubScanner()
        if market_ms is not None:
            scanner.state['server_now_ms'] = market_ms
        server = make_server(self.cfg, scanner, self.store)
        worker = threading.Thread(target=server.serve_forever, daemon=True)
        worker.start()
        try:
            connection = http.client.HTTPConnection('127.0.0.1', server.server_port, timeout=5)
            try:
                connection.request('GET', path)
                response = connection.getresponse()
                return response.status, json.loads(response.read())
            finally:
                connection.close()
        finally:
            server.shutdown()
            server.server_close()
            worker.join(timeout=2)

    def test_six_categories_and_overlap_precedence_share_one_cohort(self):
        now = self.now
        self.add('OPEN', now - 60_000)
        self.add('RECOVER', now - 1_500_000, coverage_through_ms=now - 1_500_000)
        self.add('EXPIRED', now - 7_200_000, market_deadline_ms=now - 1)
        self.add('DONE', now - 500_000, closed=now - 100_000)
        self.add('GAP', now - 600_000, closed=now - 200_000,
                 metric_valid=False, result='DATOS_INCOMPLETOS',
                 terminal_cause='recovery_deadline',
                 partial_observation=dict(coverage_through_ms=now - 300_000,
                                          tp_hit=1, mfe_r=1.2, mae_r=0.1))
        self.add('OVERLAP', now - 1_200_000, closed=now - 300_000)
        self.add('OVERLAP', now - 600_000, closed=now - 200_000,
                 metric_valid=False, result='INVALIDA')
        episodes = self.store.episodes_v4(now, limit=20)['episodes']
        by_symbol = {}
        for row in episodes:
            by_symbol.setdefault(row['symbol'], []).append(row['category'])
        self.assertEqual(by_symbol['OPEN'], ['en_curso'])
        self.assertEqual(by_symbol['RECOVER'], ['recuperando'])
        self.assertEqual(by_symbol['EXPIRED'], ['vencido_pendiente'])
        self.assertEqual(by_symbol['DONE'], ['completado'])
        self.assertEqual(by_symbol['GAP'], ['no_verificable'])
        self.assertCountEqual(by_symbol['OVERLAP'], ['completado', 'excluido_solape'])
        results = self.store.results_v4(now, self.cfg)
        self.assertEqual(results['coverage']['episodes'], 7)
        self.assertTrue(results['coverage']['reconciled'])
        self.assertEqual(sum(results['coverage'][name] for name in by_symbol['OPEN']
                             + ['recuperando', 'vencido_pendiente', 'completado',
                                'no_verificable', 'excluido_solape']), 7)

    def test_no_verifiable_metrics_are_null_and_partial_is_separate(self):
        self.add('GAP', self.now - 500_000, closed=self.now - 100_000,
                 metric_valid=False, result='DATOS_INCOMPLETOS',
                 terminal_cause='initial_page_ceiling', tp_hit=0, mfe_r=0.6, mae_r=0.3,
                 partial_observation=dict(coverage_through_ms=self.now - 200_000,
                                          tp_hit=0, mfe_r=0.6, mae_r=0.3))
        episode = self.store.episodes_v4(self.now)['episodes'][0]
        self.assertEqual(episode['category'], 'no_verificable')
        for key in ('tp_hit', 'mfe_r', 'mae_r'):
            self.assertIsNone(episode[key])
        self.assertEqual(episode['partial_observation']['mfe_r'], 0.6)
        self.assertTrue(all(policy['net_r'] is None for policy in episode['policies'].values()))
        result = self.store.results_v4(self.now, self.cfg)
        self.assertEqual(result['coverage']['no_verificable_by_cause']['initial_page_ceiling'], 1)
        self.assertEqual(result['policies']['tp1']['sample'], 0)
        self.assertEqual(result['excursions']['sample'], 0)

    def test_legacy_unknown_fields_remain_null(self):
        opened = self.now - 600_000
        with self.store.connect() as db:
            db.execute('INSERT INTO outcomes(symbol,candle,entry,stop,risk,opened,last_candle,'
                       'closed,result,tp_hit,mfe_r,mae_r,score) '
                       'VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)',
                       ('OLD', opened // 300_000 * 300_000, 100, 105, 5, opened,
                        opened, self.now - 1000, 'DATOS_INCOMPLETOS', 0, 0, 0, 70))
        episode = self.store.episodes_v4(self.now)['episodes'][0]
        self.assertEqual(episode['category'], 'no_verificable')
        self.assertIsNone(episode['strategy_version'])
        self.assertIsNone(episode['market_deadline_ms'])
        self.assertIsNone(episode['partial_observation']['mfe_r'])
        self.assertIsNone(episode['mfe_r'])
        self.assertEqual(self.store.results_v4(self.now, self.cfg)
                         ['coverage']['no_verificable_by_cause']['legacy_unverified'], 1)

    def test_policy_expectations_and_zero_sample(self):
        empty = self.store.results_v4(self.now, self.cfg)
        for policy in empty['policies'].values():
            self.assertIsNone(policy['target_rate'])
            self.assertIsNone(policy['expectancy_r'])
            self.assertIsNone(policy['profit_factor'])
        self.assertIsNone(empty['excursions']['avg_mfe_r'])
        for index, values in enumerate(((1, -1, 2), (-0.5, 1.5, -1), (0.5, -0.5, 0))):
            policy_results = {}
            for name, net in zip(('tp1', 'tp2', 'tp3'), values):
                policy_results[name] = dict(closed=self.now - 1000,
                                            result=name.upper() if net > 0 else 'STOP',
                                            net_r=net, ambiguous=index == 0)
            self.add(f'P{index}', self.now - 1_000_000 - index * 300_000,
                     closed=self.now - 1000, policy_results=policy_results)
        result = self.store.results_v4(self.now, self.cfg)
        self.assertEqual([result['policies'][name]['sample'] for name in ('tp1', 'tp2', 'tp3')], [3, 3, 3])
        self.assertEqual([result['policies'][name]['expectancy_r'] for name in ('tp1', 'tp2', 'tp3')],
                         [round((1 - 0.5 + 0.5) / 3, 4), 0.0, round((2 - 1 + 0) / 3, 4)])
        self.assertEqual(result['policies']['tp1']['profit_factor'], 3.0)
        self.assertEqual(result['policies']['tp1']['ambiguous'], 1)
        self.assertEqual(result['primary_policy'], 'tp1')

    def test_period_groups_and_signal_denominator(self):
        first = self.now - 3_000_000
        second = self.now - 1_000_000
        self.add('EARLY', first, closed=first + 1000, rr_target=1)
        self.add('LATE', second, closed=second + 1000, rr_target=2)
        with self.store.connect() as db:
            for i, observed in enumerate((first, second)):
                db.execute('INSERT INTO signals(symbol,candle,status,payload,score,created) '
                           'VALUES(?,?,?,?,?,?)', (f'S{i}', observed, 'CONFIRMACION TECNICA', '{}', 80, observed))
        all_rows = self.store.results_v4(self.now, self.cfg)
        self.assertTrue(all_rows['cohort']['mixed_config'])
        self.assertEqual(len(all_rows['cohort']['config_groups']), 2)
        self.assertEqual(all_rows['signals_confirmed'], 2)
        later = self.store.results_v4(self.now, self.cfg, since=second)
        self.assertEqual((later['coverage']['episodes'], later['signals_confirmed']), (1, 1))
        self.assertFalse(later['cohort']['mixed_config'])
        self.assertEqual(later['cohort']['oldest_opened_ms'], second)
        self.assertEqual(self.store.results_v4(self.now, self.cfg, until=first)['coverage']['episodes'], 1)

    def test_six_thousand_closures_are_not_silently_limited(self):
        opened = self.now - 500_000
        payload = dict(outcome_version=3, metric_valid=True, strategy_version='short-pump-1',
                       rr_target=2, cost_pct=0.14, track_hours=24, policy_results={})
        with self.store.connect() as db:
            db.executemany('INSERT INTO outcomes(symbol,candle,entry,stop,risk,opened,last_candle,'
                           'closed,result,tp_hit,mfe_r,mae_r,score,payload) '
                           'VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)',
                           [(f'S{i:04d}', opened // 300_000 * 300_000, 100, 105, 5,
                             opened, opened, opened + 1000, 'EXPIRADA', 0, 0.4, 0.2, 80,
                             json.dumps(payload)) for i in range(6000)])
        result = self.store.results_v4(self.now, self.cfg)
        self.assertEqual((result['coverage']['episodes'], result['coverage']['completado']), (6000, 6000))
        self.assertTrue(result['coverage']['reconciled'])
        self.assertEqual(self.store.episodes_v4(self.now, limit=500, offset=5500)['total'], 6000)

    def test_http_shape_filters_simulated_mode_and_legacy_routes(self):
        self.add('HTTP', self.now - 300_000, closed=self.now - 1000)
        status, episodes = self.request('/api/episodes?limit=1&offset=0&category=completado&symbol=http')
        self.assertEqual(status, 200)
        self.assertEqual(set(episodes), {'schema', 'generated_ms', 'data_mode', 'total', 'episodes'})
        self.assertEqual(episodes['data_mode'], 'simulated')
        self.assertEqual(episodes['total'], 1)
        self.assertEqual(set(episodes['episodes'][0]),
                         {'id', 'symbol', 'opened_ms', 'entry', 'stop', 'risk', 'targets', 'score',
                          'rr_target', 'cost_pct', 'track_hours', 'strategy_version',
                          'market_deadline_ms', 'recovery_deadline_ms', 'category', 'coverage',
                          'result', 'closed_ms', 'terminal_cause', 'tp_hit', 'mfe_r', 'mae_r',
                          'ambiguous', 'policies', 'partial_observation'})
        self.assertEqual(set(episodes['episodes'][0]['coverage']),
                         {'through_ms', 'status', 'reason', 'attempts', 'next_retry_ms',
                          'last_progress_ms', 'initial'})
        self.assertEqual(set(episodes['episodes'][0]['coverage']['initial']),
                         {'required', 'complete', 'pages', 'trades', 'terminal_reason'})
        self.assertEqual(set(episodes['episodes'][0]['policies']['tp1']),
                         {'result', 'net_r', 'closed_ms', 'ambiguous'})
        status, results = self.request('/api/results')
        self.assertEqual(status, 200)
        self.assertEqual(set(results), {'schema', 'generated_ms', 'data_mode', 'cohort',
                                        'signals_confirmed', 'coverage', 'filter', 'primary_policy',
                                        'policies', 'excursions', 'notes'})
        self.assertEqual(set(results['cohort']),
                         {'basis', 'since_ms', 'until_ms', 'oldest_opened_ms',
                          'newest_opened_ms', 'retention_days', 'mixed_config', 'config_groups'})
        self.assertEqual(set(results['coverage']),
                         {'episodes', 'en_curso', 'recuperando', 'vencido_pendiente',
                          'completado', 'no_verificable', 'excluido_solape',
                          'no_verificable_by_cause', 'reconciled'})
        self.assertEqual(set(results['policies']['tp1']),
                         {'sample', 'target', 'stop', 'expired', 'target_rate',
                          'expectancy_r', 'profit_factor', 'ambiguous'})
        self.assertEqual(results['data_mode'], 'simulated')
        self.assertEqual(set(results['policies']), {'tp1', 'tp2', 'tp3'})
        self.assertEqual(self.request('/api/episodes?category=bad')[0], 400)
        self.assertEqual(self.request('/api/episodes?limit=501')[0], 400)
        self.assertEqual(self.request('/api/results?since=9&until=1')[0], 400)
        self.assertEqual(self.request('/api/outcomes')[0], 200)
        self.assertEqual(self.request('/api/stats')[0], 200)

    def test_http_categories_use_market_clock(self):
        market_ms = self.now + 3_600_000
        self.add('CLOCK', self.now - 3_000_000, market_deadline_ms=self.now + 1_000)
        status, episodes = self.request('/api/episodes', market_ms=market_ms)
        self.assertEqual(status, 200)
        self.assertEqual(episodes['generated_ms'], market_ms)
        self.assertEqual(episodes['episodes'][0]['category'], 'vencido_pendiente')
        status, results = self.request('/api/results', market_ms=market_ms)
        self.assertEqual(status, 200)
        self.assertEqual(results['generated_ms'], market_ms)
        self.assertEqual(results['coverage']['vencido_pendiente'], 1)


if __name__ == '__main__':
    unittest.main()
