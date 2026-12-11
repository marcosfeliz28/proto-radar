"""Persistencia SQLite: señales, seguimiento de resultados y metadatos, con migraciones."""
from __future__ import annotations

import json
import math
import sqlite3
import time
from collections import Counter
from contextlib import closing, contextmanager
from pathlib import Path
from tempfile import NamedTemporaryFile

from .analysis import CONFIRMED

SCHEMA_VERSION = 4
CANDLE_MS = 300_000
CATEGORIES = ('en_curso', 'recuperando', 'vencido_pendiente', 'completado',
              'no_verificable', 'excluido_solape')
CAUSES = ('recovery_deadline', 'initial_source_limit', 'initial_page_ceiling',
          'invalid', 'legacy_unverified', 'gap')
POLICIES = ('tp1', 'tp2', 'tp3')
OUTCOME_FIELDS = ('symbol', 'candle', 'entry', 'stop', 'risk', 'opened', 'last_candle',
                  'closed', 'result', 'tp_hit', 'mfe_r', 'mae_r', 'score')


def _finite(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def _category(outcome, asof_ms, overlap=False):
    """ADR-0001 D6: la misma precedencia para lista y agregado."""
    if outcome.get('closed') is not None:
        if overlap:
            return 'excluido_solape'
        return 'completado' if outcome.get('metric_valid') is True and not outcome.get('coverage_pending') else 'no_verificable'
    deadline = outcome.get('market_deadline_ms')
    if _finite(deadline) and asof_ms >= deadline:
        return 'vencido_pendiente'
    through = outcome.get('coverage_through_ms')
    if not _finite(through):
        through = outcome.get('last_candle')
    if _finite(through):
        end = min(asof_ms, deadline) if _finite(deadline) else asof_ms
        last_close = end // CANDLE_MS * CANDLE_MS - 1
        if last_close - through > 2 * CANDLE_MS:
            return 'recuperando'
    return 'en_curso'


def _cause(outcome):
    cause = outcome.get('terminal_cause')
    if cause in CAUSES:
        return cause
    quality = outcome.get('data_quality')
    return quality if quality in ('invalid', 'legacy_unverified') else 'gap'


def _round(value, places):
    return round(value, places) if _finite(value) else None


class Store:
    def __init__(self, path):
        self.path = path

    @contextmanager
    def connect(self):
        db = sqlite3.connect(self.path, timeout=15)
        db.row_factory = sqlite3.Row
        try:
            with db:
                yield db
        finally:
            db.close()

    def init(self):
        with self.connect() as db:
            db.execute('PRAGMA journal_mode=WAL')
            db.execute('PRAGMA synchronous=NORMAL')
            db.execute('BEGIN IMMEDIATE')
            version = db.execute('PRAGMA user_version').fetchone()[0]
            if version > SCHEMA_VERSION:
                raise ValueError('Base de datos de una versión más reciente; no se modifica')
            if version == 3:
                backup = Path(f'{self.path}.v3.bak')
                if not backup.exists():
                    # La segunda conexión lee el último commit (incluido WAL)
                    # mientras el bloqueo de escritura protege toda la migración.
                    with NamedTemporaryFile(dir=backup.parent, prefix=f'.{backup.name}.',
                                            delete=False) as temporary:
                        snapshot = Path(temporary.name)
                    try:
                        with self.connect() as source, closing(sqlite3.connect(snapshot)) as destination:
                            source.backup(destination)
                        snapshot.replace(backup)
                    finally:
                        snapshot.unlink(missing_ok=True)
            db.execute('CREATE TABLE IF NOT EXISTS signals(symbol TEXT,candle INTEGER,status TEXT,payload TEXT,'
                       'PRIMARY KEY(symbol,candle,status))')
            db.execute('CREATE INDEX IF NOT EXISTS idx_signals_candle ON signals(candle DESC)')
            if version < 2:  # v1 era la tabla original de la versión 2.0
                columns = {r[1] for r in db.execute('PRAGMA table_info(signals)')}
                if 'score' not in columns:
                    db.execute('ALTER TABLE signals ADD COLUMN score REAL')
                    db.execute('ALTER TABLE signals ADD COLUMN created INTEGER')
                    for rowid, payload in db.execute('SELECT rowid,payload FROM signals').fetchall():
                        try:
                            data = json.loads(payload)
                            db.execute('UPDATE signals SET score=?,created=? WHERE rowid=?',
                                       (data.get('score'), data.get('observed'), rowid))
                        except (ValueError, AttributeError):
                            pass
                db.execute('CREATE INDEX IF NOT EXISTS idx_signals_symbol ON signals(symbol,candle DESC)')
                db.execute('CREATE TABLE IF NOT EXISTS meta(key TEXT PRIMARY KEY,value TEXT)')
                db.execute('CREATE TABLE IF NOT EXISTS outcomes(symbol TEXT,candle INTEGER,entry REAL,stop REAL,'
                           'risk REAL,opened INTEGER,last_candle INTEGER,closed INTEGER,result TEXT,'
                           'tp_hit INTEGER DEFAULT 0,mfe_r REAL DEFAULT 0,mae_r REAL DEFAULT 0,score REAL,'
                           'PRIMARY KEY(symbol,candle))')
                db.execute('CREATE INDEX IF NOT EXISTS idx_outcomes_open ON outcomes(closed)')
            # El esquema 3 conserva las columnas/indexes anteriores y añade la
            # evidencia del seguimiento. No inventa cierres para registros v3.0.
            columns = {r[1] for r in db.execute('PRAGMA table_info(outcomes)')}
            if 'payload' not in columns:
                db.execute('ALTER TABLE outcomes ADD COLUMN payload TEXT')
            db.execute('CREATE INDEX IF NOT EXISTS idx_outcomes_opened ON outcomes(opened DESC)')
            db.execute('CREATE INDEX IF NOT EXISTS idx_outcomes_pending ON outcomes(closed,opened,symbol,candle)')
            db.execute('CREATE INDEX IF NOT EXISTS idx_outcomes_symbol_open '
                       'ON outcomes(symbol) WHERE closed IS NULL')
            db.execute('CREATE INDEX IF NOT EXISTS idx_outcomes_timeline ON outcomes(opened,symbol,candle)')
            db.execute(f'PRAGMA user_version={SCHEMA_VERSION}')

    # --- metadatos --------------------------------------------------------
    def get_meta(self, key, default=None):
        with self.connect() as db:
            row = db.execute('SELECT value FROM meta WHERE key=?', (key,)).fetchone()
        return row[0] if row else default

    def set_meta(self, key, value):
        with self.connect() as db:
            db.execute('INSERT INTO meta VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value',
                       (key, str(value)))

    # --- señales ----------------------------------------------------------
    def save_signals(self, rows, retention_days=30):
        """Guarda señales nuevas y purga las antiguas. Devuelve las que no existían."""
        fresh = []
        cutoff = int((time.time() - retention_days * 86400) * 1000)
        with self.connect() as db:
            db.execute('DELETE FROM signals WHERE candle<?', (cutoff,))
            db.execute('DELETE FROM outcomes WHERE closed IS NOT NULL AND opened<?', (cutoff,))
            for r in rows:
                cur = db.execute('INSERT OR IGNORE INTO signals(symbol,candle,status,payload,score,created) '
                                 'VALUES(?,?,?,?,?,?)',
                                 (r['symbol'], r['candle'], r['status'], json.dumps(r), r['score'], r['observed']))
                if cur.rowcount:
                    fresh.append(r)
        return fresh

    def history(self, symbol=None, status=None, since=None, min_score=None, limit=200, offset=0):
        where, args = [], []
        for clause, value in (('symbol LIKE ?', f'%{symbol}%' if symbol else None), ('status=?', status),
                              ('candle>=?', since), ('score>=?', min_score)):
            if value is not None:
                where.append(clause)
                args.append(value)
        sql = 'SELECT payload FROM signals' + (' WHERE ' + ' AND '.join(where) if where else '')
        sql += ' ORDER BY candle DESC LIMIT ? OFFSET ?'
        with self.connect() as db:
            return [json.loads(r[0]) for r in db.execute(sql, (*args, limit, offset))]

    # --- seguimiento ------------------------------------------------------
    def open_outcome(self, row):
        """Abre como máximo un seguimiento por símbolo, también entre procesos.

        El historial de señales se guarda por separado. BEGIN IMMEDIATE hace
        atómica la comprobación y la inserción sin borrar solapamientos antiguos.
        Devuelve True únicamente cuando se ha insertado el seguimiento.
        """
        from .tracker import new_outcome
        o = new_outcome(row)
        with self.connect() as db:
            db.execute('BEGIN IMMEDIATE')
            if db.execute('SELECT 1 FROM outcomes WHERE symbol=? AND closed IS NULL LIMIT 1',
                          (o['symbol'],)).fetchone():
                return False
            fields = ','.join(OUTCOME_FIELDS) + ',payload'
            values = [o.get(field) for field in OUTCOME_FIELDS]
            cur = db.execute(f'INSERT OR IGNORE INTO outcomes({fields}) VALUES({",".join("?" for _ in range(len(values) + 1))})',
                             (*values, json.dumps(o, allow_nan=False)))
            return bool(cur.rowcount)

    @staticmethod
    def _outcome(row):
        base = dict(row)
        payload = base.pop('payload', None)
        try:
            data = json.loads(payload) if payload else {}
            if not isinstance(data, dict):
                data = {}
        except (ValueError, TypeError):
            data = {}
        data.update(base)  # las columnas consultables son la autoridad
        if not payload or not data.get('outcome_version'):
            data.update(outcome_version=1, metric_valid=False,
                        data_quality='legacy_unverified', realized_r_tp1=None)
        return data

    def outcomes(self, only_open=False, limit=500):
        sql = 'SELECT * FROM outcomes' + (' WHERE closed IS NULL' if only_open else '') + ' ORDER BY opened DESC LIMIT ?'
        with self.connect() as db:
            return [self._outcome(r) for r in db.execute(sql, (limit,))]

    def _episode_cohort(self, asof_ms, since=None, until=None, symbol=None):
        """Lee todos los episodios retenidos antes de filtrar para detectar solapes.

        El prefijo de un periodo también puede contener el episodio que ocupa un
        símbolo; limitar primero la consulta daría otra categoría al solapado.
        """
        with self.connect() as db:
            rows = [self._outcome(row) for row in db.execute(
                'SELECT * FROM outcomes ORDER BY opened,symbol,candle')]
        occupied_until = {}
        cohort = []
        for outcome in rows:
            key = outcome['symbol']
            end = occupied_until.get(key)
            overlap = outcome.get('closed') is not None and end is not None and outcome['opened'] <= end
            if not overlap and (end is None or outcome['opened'] > end):
                occupied_until[key] = (float('inf') if outcome.get('closed') is None
                                       else max(outcome['closed'], outcome['opened']))
            opened = outcome['opened']
            if ((since is None or opened >= since) and (until is None or opened <= until)
                    and (symbol is None or key == symbol)):
                cohort.append((outcome, _category(outcome, asof_ms, overlap)))
        return cohort

    @staticmethod
    def _episode_view(outcome, category):
        def value(name):
            return outcome.get(name)

        initial = outcome.get('entry_coverage') or {}
        if not isinstance(initial, dict):
            initial = {}
        partial = outcome.get('partial_observation')
        if category == 'no_verificable':
            if not isinstance(partial, dict):
                # Los ceros por defecto de las filas anteriores al versionado
                # no prueban que se observara ese tramo del mercado.
                partial = ({name: value(name) for name in ('tp_hit', 'mfe_r', 'mae_r')}
                           if value('outcome_version') != 1 and value('data_quality') != 'invalid' else
                           {name: None for name in ('tp_hit', 'mfe_r', 'mae_r')})
                partial['coverage_through_ms'] = value('coverage_through_ms')
            partial = dict(through_ms=partial.get('coverage_through_ms', partial.get('through_ms')),
                           tp_hit=partial.get('tp_hit'), mfe_r=partial.get('mfe_r'),
                           mae_r=partial.get('mae_r'))
        else:
            partial = None
        policy_results = value('policy_results') or {}
        if not isinstance(policy_results, dict):
            policy_results = {}
        policies = {}
        for name in POLICIES:
            policy = policy_results.get(name) or {}
            if not isinstance(policy, dict):
                policy = {}
            policies[name] = dict(result=policy.get('result'),
                                  net_r=None if category == 'no_verificable' else _round(policy.get('net_r'), 4),
                                  closed_ms=policy.get('closed'), ambiguous=bool(policy.get('ambiguous')))
        opened = value('opened')
        required = opened % CANDLE_MS != 0 if isinstance(opened, int) else None
        coverage = dict(through_ms=value('coverage_through_ms'), status=value('coverage_status'),
                        reason=value('coverage_reason'), attempts=value('recovery_attempts'),
                        next_retry_ms=value('next_retry_ms'), last_progress_ms=value('last_progress_ms'),
                        initial=dict(required=required, complete=value('initial_coverage_done'),
                                     pages=initial.get('page_count'), trades=initial.get('trade_count'),
                                     terminal_reason=initial.get('terminal_reason')))
        return dict(id=f"{outcome['symbol']}:{outcome['candle']}", symbol=value('symbol'),
                    opened_ms=opened, entry=value('entry'), stop=value('stop'),
                    risk=value('risk'), targets=value('targets'), score=value('score'),
                    rr_target=value('rr_target'), cost_pct=value('cost_pct'),
                    track_hours=value('track_hours'), strategy_version=value('strategy_version'),
                    market_deadline_ms=value('market_deadline_ms'),
                    recovery_deadline_ms=value('recovery_deadline_ms'), category=category,
                    coverage=coverage, result=value('result'), closed_ms=value('closed'),
                    terminal_cause=value('terminal_cause'),
                    tp_hit=None if category == 'no_verificable' else value('tp_hit'),
                    mfe_r=None if category == 'no_verificable' else _round(value('mfe_r'), 4),
                    mae_r=None if category == 'no_verificable' else _round(value('mae_r'), 4),
                    ambiguous=bool(value('ambiguous')), policies=policies,
                    partial_observation=partial)

    def episodes_v4(self, asof_ms, *, limit=100, offset=0, category=None, symbol=None,
                    data_mode='live'):
        cohort = self._episode_cohort(asof_ms, symbol=symbol)
        if category is not None:
            cohort = [(outcome, kind) for outcome, kind in cohort if kind == category]
        cohort.sort(key=lambda pair: (pair[0]['opened'], pair[0]['symbol'], pair[0]['candle']), reverse=True)
        return dict(schema=1, generated_ms=asof_ms, data_mode=data_mode, total=len(cohort),
                    episodes=[self._episode_view(outcome, kind)
                              for outcome, kind in cohort[offset:offset + limit]])

    def results_v4(self, asof_ms, cfg, *, since=None, until=None, data_mode='live'):
        cohort = self._episode_cohort(asof_ms, since=since, until=until)
        counts = Counter(kind for _, kind in cohort)
        coverage = dict(episodes=len(cohort), **{kind: counts[kind] for kind in CATEGORIES})
        causes = Counter(_cause(outcome) for outcome, kind in cohort if kind == 'no_verificable')
        coverage['no_verificable_by_cause'] = {cause: causes[cause] for cause in CAUSES}
        coverage['reconciled'] = (len(cohort) == sum(counts[kind] for kind in CATEGORIES))
        groups = Counter((o.get('strategy_version'), o.get('rr_target'), o.get('cost_pct'),
                          o.get('track_hours')) for o, _ in cohort)
        config_groups = [dict(strategy_version=key[0], rr_target=key[1], cost_pct=key[2],
                              track_hours=key[3], episodes=count)
                         for key, count in sorted(groups.items(), key=lambda item: repr(item[0]))]
        complete = [o for o, kind in cohort if kind == 'completado']
        policies = {}
        notes = ['Resultados modelados, sin ejecución real.']
        for name in POLICIES:
            rows = []
            for outcome in complete:
                policy = (outcome.get('policy_results') or {}).get(name) or {}
                if (isinstance(policy, dict) and policy.get('closed') is not None
                        and _finite(policy.get('net_r'))):
                    rows.append(policy)
            sample = len(rows)
            targets = sum(row.get('result') == name.upper() for row in rows)
            stops = sum(row.get('result') == 'STOP' for row in rows)
            expired = sum(row.get('result') == 'EXPIRADA' for row in rows)
            gains = sum(max(row['net_r'], 0) for row in rows)
            losses = -sum(min(row['net_r'], 0) for row in rows)
            policies[name] = dict(sample=sample, target=targets, stop=stops, expired=expired,
                                  target_rate=round(100 * targets / sample, 1) if sample else None,
                                  expectancy_r=round(sum(row['net_r'] for row in rows) / sample, 4) if sample else None,
                                  profit_factor=round(gains / losses, 4) if losses else None,
                                  ambiguous=sum(bool(row.get('ambiguous')) for row in rows))
            if sample < len(complete):
                notes.append(f'{name.upper()}: {len(complete) - sample} episodios completados sin política cerrada y R neto finito.')
        excursions = [o for o in complete if _finite(o.get('mfe_r')) and _finite(o.get('mae_r'))]
        excluded_excursions = len(complete) - len(excursions)
        if excluded_excursions:
            episode_label = 'episodio completado' if excluded_excursions == 1 else 'episodios completados'
            notes.append(f'Excursiones: {excluded_excursions} {episode_label} sin MFE y MAE finitos.')
        opened = [o['opened'] for o, _ in cohort]
        conditions = ['status=?']
        arguments = [CONFIRMED]
        if since is not None:
            conditions.append('created>=?')
            arguments.append(since)
        if until is not None:
            conditions.append('created<=?')
            arguments.append(until)
        with self.connect() as db:
            signals = db.execute('SELECT COUNT(*) FROM signals WHERE ' + ' AND '.join(conditions),
                                 arguments).fetchone()[0]
        return dict(schema=1, generated_ms=asof_ms, data_mode=data_mode,
                    cohort=dict(basis='episodes_by_opened', since_ms=since, until_ms=until,
                                oldest_opened_ms=min(opened) if opened else None,
                                newest_opened_ms=max(opened) if opened else None,
                                retention_days=cfg.retention_days, mixed_config=len(groups) > 1,
                                config_groups=config_groups),
                    signals_confirmed=signals, coverage=coverage,
                    filter=dict(rr_target=cfg.rr_target, min_net_rr=cfg.min_net_rr),
                    primary_policy='tp1', policies=policies,
                    excursions=dict(sample=len(excursions),
                                    avg_mfe_r=round(sum(o['mfe_r'] for o in excursions) / len(excursions), 3)
                                    if excursions else None,
                                    avg_mae_r=round(sum(o['mae_r'] for o in excursions) / len(excursions), 3)
                                    if excursions else None), notes=notes)

    def count_open(self):
        with self.connect() as db:
            return db.execute('SELECT COUNT(*) FROM outcomes WHERE closed IS NULL').fetchone()[0]

    def pending_batch(self, after=None, limit=500):
        """Página estable de pendientes para el cursor de seguimiento, del más antiguo."""
        sql = 'SELECT * FROM outcomes WHERE closed IS NULL'
        args = []
        if after is not None:
            sql += ' AND (opened,symbol,candle) > (?,?,?)'
            args.extend(after)
        sql += ' ORDER BY opened,symbol,candle LIMIT ?'
        with self.connect() as db:
            return [self._outcome(r) for r in db.execute(sql, (*args, limit))]

    def update_outcome(self, o):
        with self.connect() as db:
            db.execute('UPDATE outcomes SET last_candle=?,closed=?,result=?,tp_hit=?,mfe_r=?,mae_r=?,payload=? '
                       'WHERE symbol=? AND candle=?',
                       (o['last_candle'], o['closed'], o['result'], o['tp_hit'], o['mfe_r'], o['mae_r'],
                        json.dumps(o, allow_nan=False), o['symbol'], o['candle']))

    def stats(self):
        """Separa observaciones descriptivas de rendimientos con trazabilidad.

        La primera entrada por símbolo prevalece hasta su cierre, inclusive,
        aunque carezca de métricas. Las filas heredadas solapadas se conservan
        pero no aumentan la muestra elegible. Sigue sin ser una cartera real.
        """
        with self.connect() as db:
            counts = db.execute('SELECT COUNT(*),SUM(closed IS NULL) FROM outcomes').fetchone()
            rows = db.execute('SELECT * FROM outcomes WHERE closed IS NOT NULL '
                              'ORDER BY opened DESC,symbol DESC,candle DESC LIMIT 5000').fetchall()
            sample_keys = {(r['symbol'], r['candle']) for r in rows}
            overlaps, occupied_until = set(), {}
            # Solo cuatro columnas; el índice de opened evita ordenar payloads.
            # Recorrer también el prefijo retenido evita admitir un solapamiento
            # por el mero hecho de que su primera entrada salió del límite 5000.
            for r in db.execute('SELECT symbol,candle,opened,closed FROM outcomes '
                                'ORDER BY opened,symbol,candle'):
                key = (r['symbol'], r['candle'])
                end = occupied_until.get(r['symbol'])
                if end is not None and r['opened'] <= end:
                    if key in sample_keys:
                        overlaps.add(key)
                    continue
                occupied_until[r['symbol']] = (float('inf') if r['closed'] is None
                                                else max(r['closed'], r['opened']))
        closed = [self._outcome(row) for row in rows]
        n = len(closed)
        valid = [o for o in closed if o.get('metric_valid') is True and not o.get('coverage_pending')
                 and (o['symbol'], o['candle']) not in overlaps]
        excluded = {}
        for o in closed:
            if (o['symbol'], o['candle']) in overlaps:
                reason = 'overlap'
                excluded[reason] = excluded.get(reason, 0) + 1
            elif not o.get('metric_valid') or o.get('coverage_pending'):
                reason = (o.get('coverage_status') if o.get('coverage_pending') else o.get('data_quality')) or 'unknown'
                excluded[reason] = excluded.get(reason, 0) + 1
        out = dict(closed=n, open=int(counts[1] or 0), results={}, tp1_rate=None,
                   stop_first_rate=None, avg_mfe_r=None, avg_mae_r=None,
                   metric_eligible=len(valid), metric_excluded=n - len(valid),
                   overlap_excluded=len(overlaps),
                   excluded_quality=excluded, ambiguous=sum(bool(o.get('ambiguous')) for o in closed),
                   expectancy_r_tp1=None, net_sample_tp1=0, profit_factor_tp1=None,
                   closed_total=int(counts[0] or 0) - int(counts[1] or 0), sample_limit=5000,
                   policy='Salida completa en TP1 o stop; expiración al cierre documentado',
                   overlap_policy='Primera entrada por símbolo hasta su cierre inclusive; evidencia heredada preservada',
                   note=('Estadística de resultados modelados, sin ejecución real. Solapamientos por símbolo '
                         'excluidos; pueden persistir correlaciones entre símbolos. Últimos 5000 cierres '
                         'de la base retenida; las purgas limitan la historia observable.'))
        if n:
            for o in closed:
                out['results'][o['result']] = out['results'].get(o['result'], 0) + 1
        if valid:
            m = len(valid)
            out['tp1_rate'] = round(100 * sum(o['tp_hit'] >= 1 for o in valid) / m, 1)
            out['stop_first_rate'] = round(100 * sum(o['result'] == 'STOP' for o in valid) / m, 1)
            out['avg_mfe_r'] = round(sum(o['mfe_r'] for o in valid) / m, 3)
            out['avg_mae_r'] = round(sum(o['mae_r'] for o in valid) / m, 3)
            returns = [o['realized_r_tp1'] for o in valid
                       if isinstance(o.get('realized_r_tp1'), (int, float))
                       and math.isfinite(o['realized_r_tp1'])]
            if returns:
                out['net_sample_tp1'] = len(returns)
                out['expectancy_r_tp1'] = round(sum(returns) / len(returns), 4)
                loss = -sum(x for x in returns if x < 0)
                if loss:
                    out['profit_factor_tp1'] = round(sum(x for x in returns if x > 0) / loss, 4)
        return out

    def optimize(self):
        with self.connect() as db:
            db.execute('PRAGMA optimize')
            db.execute('PRAGMA wal_checkpoint(TRUNCATE)')

    def healthy(self):
        try:
            with self.connect() as db:
                db.execute('SELECT 1 FROM signals LIMIT 1').fetchall()
            return True
        except sqlite3.Error:
            return False
