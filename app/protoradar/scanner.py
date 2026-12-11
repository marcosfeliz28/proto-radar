"""Ciclo de barrido: universo, candidatos, microestructura, persistencia, avisos y seguimiento."""
from __future__ import annotations

import bisect
import copy
import logging
import math
import threading
import urllib.parse

from . import __version__
from .analysis import CONFIRMED, analyze, has_pump
from .binance import ApiError, RateLimited
from .notify import outcome_message, signal_message
from .tracker import (advance, close_unverifiable, initialize_recovery,
                      consume_entry_page, new_entry_coverage, validate_outcome)

log = logging.getLogger('radar.scan')
STALE_TICKER_MS = 10 * 60 * 1000
CANDLE_MS = 300_000
TRADE_PAGE_SIZE = 1000
# Un seguimiento muy activo no consume por sí solo todo el presupuesto del ciclo.
REQUESTS_PER_OUTCOME = 2


class Scanner:
    def __init__(self, cfg, client, store, telegram=None):
        self.cfg, self.client, self.store, self.telegram = cfg, client, store, telegram
        self.lock = threading.Lock()
        self.state = dict(status='Iniciando', rows=[], updated=None, universe=0, scanned=0, errors=0,
                          version=0, app_version=__version__, interval=cfg.scan_seconds, next_scan=None,
                          selected=0, attempted=0, partial=False, api_paused=False,
                          data_mode='simulated' if urllib.parse.urlparse(cfg.api_base).hostname in ('localhost', '127.0.0.1', '::1') else 'live',
                          last_error='', btc=None, scan_ms=None, tracking=0, cost_pct=cfg.cost_pct,
                          telegram=cfg.telegram_enabled, started=client.clock(),
                          config_warnings=list(cfg.warnings))
        self.symbols = {}          # símbolo -> dict(tick, onboard)
        self.symbols_at = 0.0
        self.rotation = 0
        self._rotation_after = None
        self._tracking_after = None
        self.last_alert = {}       # símbolo -> momento del último aviso
        self.last_optimize = client.clock()
        self.tracking_metrics = dict(tracking_requests=0, tracking_deferred=0,
                                     tracking_request_budget=cfg.track_max)

    # --- estado compartido con el servidor --------------------------------
    def snapshot(self):
        with self.lock:
            state = dict(self.state)
        # El frontend compara observaciones y antigüedad en el mismo reloj de
        # mercado, incluso si el reloj de su navegador está adelantado/atrasado.
        state['server_now_ms'] = self.client.now_ms()
        return state

    def _clock(self):
        """Reloj local del cliente; no mezclar una pausa inyectada con el del host."""
        return self.client.clock()

    def _api_paused(self):
        return self.client.snapshot().get('pause_until', 0) > self._clock()

    def _publish(self, **changes):
        with self.lock:
            self.state.update(changes, **self.client.snapshot())
            self.state['version'] += 1

    # --- pasos del barrido ------------------------------------------------
    def refresh_universe(self):
        if self.symbols and self._clock() - self.symbols_at < 3600:
            return
        self.client.sync_time()
        info = self.client.get('/fapi/v1/exchangeInfo', expect=dict)
        symbols = {}
        for x in info.get('symbols', []):
            if x.get('status') == 'TRADING' and x.get('contractType') == 'PERPETUAL' and x.get('quoteAsset') == 'USDT':
                tick = next((float(f['tickSize']) for f in x.get('filters', [])
                             if f.get('filterType') == 'PRICE_FILTER'), None)
                symbols[x['symbol']] = dict(tick=tick, onboard=x.get('onboardDate'))
        if not symbols:
            raise ApiError('Catálogo de símbolos vacío')
        self.symbols, self.symbols_at = symbols, self._clock()
        log.info('Catálogo actualizado: %d perpetuos USDT', len(symbols))

    def pick(self, tickers, now_ms):
        """Reserva líderes 24h, añade rebotes direccionales y una rotación estable.

        lastPrice/lowPrice mide recuperación desde el mínimo de 24h, no un cambio
        de 15 minutos. Un desplome con lastPrice cerca del mínimo no gana prioridad
        por la amplitud de su caída. HOT_COUNT conserva sus plazas diarias; las
        plazas REBOUND_COUNT adicionales tienen un presupuesto visible y explícito.
        La rotación usa un cursor por símbolo; cambios en los líderes no desplazan
        un índice sobre una lista variable ni dejan símbolos permanentemente atrás.
        """
        eligible = {}
        for symbol, ticker in tickers.items():
            try:
                age = now_ms - int(ticker.get('closeTime', now_ms))
                volume = float(ticker['quoteVolume'])
                day = float(ticker['priceChangePercent'])
                if (not -60_000 <= age <= STALE_TICKER_MS or
                        not all(math.isfinite(x) for x in (volume, day)) or
                        volume < self.cfg.min_volume):
                    continue
            except (KeyError, TypeError, ValueError, OverflowError):
                continue
            rebound = None
            try:
                low, live = float(ticker['lowPrice']), float(ticker['lastPrice'])
                if math.isfinite(low) and math.isfinite(live) and 0 < low <= live:
                    rebound = 100 * (live / low - 1)
            except (KeyError, TypeError, ValueError, OverflowError):
                pass
            eligible[symbol] = (day, rebound)

        day_rank = sorted(eligible, key=lambda s: (-eligible[s][0], s))
        rebound_rank = sorted((s for s in eligible if eligible[s][1] is not None and eligible[s][1] > 0),
                              key=lambda s: (-eligible[s][1], -eligible[s][0], s))
        hot = day_rank[:self.cfg.hot_count]
        chosen = set(hot)
        rebounding = []
        for symbol in rebound_rank:
            if len(rebounding) >= self.cfg.rebound_count:
                break
            if symbol not in chosen:
                rebounding.append(symbol)
                chosen.add(symbol)

        names = sorted(eligible)
        rotating = []
        if names:
            start = bisect.bisect_right(names, self._rotation_after) if self._rotation_after else 0
            for i in range(len(names)):
                if len(rotating) >= self.cfg.rotate_count:
                    break
                symbol = names[(start + i) % len(names)]
                if symbol not in chosen:
                    rotating.append(symbol)
                    chosen.add(symbol)
                    self._rotation_after = symbol
            self.rotation += len(rotating)
        return hot + rebounding + rotating

    @staticmethod
    def _closed_snapshot(klines, asof_ms):
        """Fija qué velas estaban cerradas al pedirlas, antes de otras consultas.

        Una vela descargada todavía abierta no se convierte en una vela final
        simplemente porque su cierre ocurra mientras se consulta microestructura.
        """
        try:
            return [k for k in klines if int(k[6]) < asof_ms]
        except (TypeError, ValueError, IndexError, OverflowError):
            raise ApiError('Velas malformadas') from None

    def analyze_symbol(self, s, klines, ticker, premium, btc_day, now_ms):
        klines = self._closed_snapshot(klines, now_ms)
        if not has_pump(klines, ticker, now_ms=now_ms):
            return None  # sin pump: no se calculan indicadores ni se pide microestructura
        meta = self.symbols.get(s, {})
        get = self.client.get
        oi = get('/futures/data/openInterestHist', expect=list, symbol=s, period='5m', limit=13)
        first = float(oi[0]['sumOpenInterest']) if len(oi) > 1 else 0
        oi_change = 100 * (float(oi[-1]['sumOpenInterest']) / first - 1) if first > 0 else None
        oi_value = float(oi[-1].get('sumOpenInterestValue', 0)) or None if oi else None
        ratios = [float(x['buySellRatio']) for x in get('/futures/data/takerlongshortRatio', expect=list,
                                                         symbol=s, period='5m', limit=3)]
        taker = sum(ratios) / len(ratios) if ratios else None
        book = get('/fapi/v1/ticker/bookTicker', expect=dict, symbol=s)
        bid, ask = float(book['bidPrice']), float(book['askPrice'])
        spread = 100 * (ask - bid) / ((ask + bid) / 2) if 0 < bid <= ask else None
        fresh = get('/fapi/v2/ticker/price', expect=dict, symbol=s)
        observed_ms = self.client.now_ms()
        row = analyze(
            s, klines, dict(ticker, lastPrice=fresh['price']), oi=oi_change, oi_value=oi_value,
            taker=taker, spread=spread, funding=premium.get('funding'), mark=premium.get('mark'),
            next_funding=premium.get('next'), tick=meta.get('tick'), btc_day=btc_day,
            now_ms=observed_ms, cfg=self.cfg,
            listed_days=(observed_ms - meta['onboard']) / 86_400_000 if meta.get('onboard') else None,
        )
        if row is not None:
            row['candle_data_asof'] = now_ms
            row['data_complete'] = True
        return row

    @staticmethod
    def _candle_map(klines, asof_ms):
        """Indexa solo barras finales con duración y cuadrícula esperadas."""
        bars = {}
        for k in Scanner._closed_snapshot(klines, asof_ms):
            try:
                opened, closed = int(k[0]), int(k[6])
            except (TypeError, ValueError, IndexError, OverflowError):
                raise ApiError('Velas de seguimiento malformadas') from None
            if opened % CANDLE_MS or closed != opened + CANDLE_MS - 1:
                raise ApiError('Velas de seguimiento fuera de la cuadrícula 5m')
            if opened in bars:
                try:
                    previous = tuple(float(bars[opened][i]) for i in (1, 2, 3, 4))
                    current = tuple(float(k[i]) for i in (1, 2, 3, 4))
                except (TypeError, ValueError, IndexError, OverflowError):
                    raise ApiError('Velas duplicadas malformadas') from None
                if previous != current or not all(math.isfinite(v) for v in previous + current):
                    raise ApiError('Velas cerradas contradictorias para el mismo instante')
            bars[opened] = k
        return bars

    @staticmethod
    def _exact_integer(value):
        """No convertir un ID/instante fraccionario o booleano en evidencia válida."""
        if isinstance(value, bool):
            raise ValueError('Entero inválido')
        parsed = int(value)
        if value != parsed and str(value) != str(parsed):
            raise ValueError('Entero fraccionario o no canónico')
        return parsed

    @staticmethod
    def _contiguous(bars, start_ms, end_ms):
        """No saltar huecos utilizando velas más nuevas de la caché del radar."""
        out = []
        while start_ms + CANDLE_MS - 1 <= end_ms and start_ms in bars:
            out.append(bars[start_ms])
            start_ms += CANDLE_MS
        return out

    def _entry_page(self, o, asof_ms):
        """Añade una página verificable de la primera fracción de vela.

        La consulta inicial usa tiempos inclusivos. Las siguientes usan únicamente
        fromId (inclusivo); Binance desaconseja mezclarlo con startTime/endTime.
        Una página llena no prueba que se agotó el intervalo: se continúa hasta
        una página corta/vacía o una operación posterior al límite solicitado.
        """
        start = int(o['opened'])
        end = (start // CANDLE_MS + 1) * CANDLE_MS - 1
        packet = o.setdefault('entry_coverage', new_entry_coverage(o, asof_ms))
        if packet.get('start_ms') != start or packet.get('end_ms') != end:
            raise ApiError('Límites persistidos de entrada no válidos')
        params = dict(symbol=o['symbol'], limit=TRADE_PAGE_SIZE)
        next_id = packet.get('next_id')
        if next_id is None:
            params.update(startTime=start, endTime=end)
        else:
            params['fromId'] = self._exact_integer(next_id)
        page = self.client.get('/fapi/v1/aggTrades', expect=list, **params)
        if len(page) > TRADE_PAGE_SIZE:
            raise ApiError('Página aggTrades demasiado grande')
        previous_id = self._exact_integer(next_id) - 1 if next_id is not None else None
        previous_time = packet.get('last_trade_ms')
        accepted = []
        past_end = False
        for item in page:
            try:
                trade_id = self._exact_integer(item['a'])
                timestamp, price = self._exact_integer(item['T']), float(item['p'])
            except (KeyError, TypeError, ValueError, OverflowError):
                raise ApiError('Operación aggTrades malformada') from None
            if (trade_id < 0 or not math.isfinite(price) or price <= 0
                    or (previous_id is not None and trade_id != previous_id + 1)
                    or (previous_time is not None and timestamp < previous_time)):
                raise ApiError('Secuencia aggTrades incompleta o desordenada')
            if timestamp < start:
                raise ApiError('aggTrades devolvió operaciones anteriores a la entrada')
            previous_id, previous_time = trade_id, timestamp
            if timestamp > end:
                past_end = True
            else:
                accepted.append(dict(a=trade_id, T=timestamp, p=str(item['p'])))
        terminal_reason = ('past_end' if past_end else 'empty_page' if not page else
                           'short_page' if len(page) < TRADE_PAGE_SIZE else None)
        consume_entry_page(o, packet, accepted, asof_ms, terminal_reason)
        return packet

    def _migrate_entry_coverage(self, o, asof_ms):
        """Replay a validated 3.2 checkpoint once; invalid legacy data restarts."""
        old = o.get('entry_coverage')
        if not isinstance(old, dict) or 'trades' not in old:
            return
        packet = new_entry_coverage(o, asof_ms)
        try:
            if (old.get('start_ms') != packet['start_ms'] or
                    old.get('end_ms') != packet['end_ms']):
                raise ValueError('interval')
            raw = old['trades']
            if not isinstance(raw, list):
                raise ValueError('trades')
            accepted = []
            previous_id = previous_time = None
            for item in raw:
                trade_id = self._exact_integer(item['a'])
                timestamp = self._exact_integer(item['T'])
                price = str(item['p'])
                value = float(price)
                if (trade_id < 0 or not packet['start_ms'] <= timestamp <= packet['end_ms']
                        or not math.isfinite(value) or value <= 0
                        or previous_id is not None and trade_id != previous_id + 1
                        or previous_time is not None and timestamp < previous_time):
                    raise ValueError('sequence')
                accepted.append(dict(a=trade_id, T=timestamp, p=price))
                previous_id, previous_time = trade_id, timestamp
            count = self._exact_integer(old.get('page_count', 0))
            if count < 0 or (accepted and count == 0):
                raise ValueError('pages')
            next_id = old.get('next_id')
            if next_id is not None and (not accepted or self._exact_integer(next_id) != previous_id + 1):
                raise ValueError('cursor')
            if old.get('complete') and old.get('terminal_reason') not in ('short_page', 'empty_page', 'past_end'):
                raise ValueError('terminal')
            # Replay through the same processor but retain the legacy page count.
            if accepted or old.get('complete'):
                consume_entry_page(o, packet, accepted, asof_ms,
                    old.get('terminal_reason') if old.get('complete') else None)
            packet['page_count'] = count
            if packet['complete'] and o.get('initial_coverage_evidence'):
                o['initial_coverage_evidence']['page_count'] = count
            o['entry_coverage'] = packet
        except (KeyError, TypeError, ValueError, OverflowError):
            if old.get('complete') and old.get('terminal_reason') not in ('short_page', 'empty_page', 'past_end'):
                o['coverage_reason'] = 'initial_terminal_proof_missing'
            o['entry_coverage'] = packet

    def track(self, klines_by_symbol, now_ms, *, allow_fetch=True):
        """Recupera cobertura hasta su plazo operativo, con presupuesto explícito.

        Todos los cálculos de este pase usan un único corte de datos, fijado antes
        de pedir red. TRACK_MAX cuenta peticiones, no símbolos. Cada resultado
        puede consumir como máximo dos en un pase y persiste su progreso; una
        pausa o un presupuesto agotado dejan cobertura pendiente, no una pérdida
        definitiva inventada. La caché nunca permite saltar barras faltantes.
        """
        asof_ms = min(int(now_ms), int(self.client.now_ms()))
        extra, deferred, unavailable = 0, 0, set()
        open_items = self.store.pending_batch(after=self._tracking_after, limit=500)
        if not open_items and self._tracking_after is not None:
            self._tracking_after = None
            open_items = self.store.pending_batch(limit=500)
        cursor_can_move = True
        for o in open_items:
            key = (o['opened'], o['symbol'], o['candle'])
            before = copy.deepcopy(o)
            track_hours = o.get('track_hours', self.cfg.track_hours)
            requests_for_item = 0
            needs_more = False
            paused_here = False
            terminal_pass = False
            retry_wait = False

            def fetch_block():
                if not allow_fetch or self._api_paused():
                    return 'api_pause'
                if retry_wait:
                    previous = before.get('coverage_reason')
                    return previous if previous not in (None, 'api_pause', 'request_budget') else 'retry_backoff'
                if (o['symbol'] in unavailable or self.cfg.track_max <= extra
                        or requests_for_item >= REQUESTS_PER_OUTCOME):
                    return 'request_budget'
                return None

            def mark_pending(reason):
                nonlocal needs_more
                needs_more = True
                o['coverage_reason'] = reason
                if o.get('closed') is None:
                    kind = ('pending_candles' if o.get('initial_coverage_done')
                            else 'pending_initial')
                    o.update(metric_valid=False, coverage_pending=True, coverage_status=kind,
                             realized_r_tp1=None, net_r=None)
                    if not o.get('quality_issue'):
                        o['data_quality'] = kind

            try:
                if validate_outcome(o, asof_ms, track_hours) is not None:
                    initialize_recovery(o, track_hours, self.cfg.recovery_grace_hours)
                    opened = int(o['opened'])
                    terminal_pass = asof_ms >= o['recovery_deadline_ms']
                    next_retry = o['next_retry_ms']
                    retry_wait = not terminal_pass and next_retry is not None and asof_ms < next_retry
                    initial_end = (opened // CANDLE_MS + 1) * CANDLE_MS - 1
                    needs_initial = (opened % CANDLE_MS != 0 and
                                     int(o.get('last_candle', opened - 1)) < initial_end)
                    if needs_initial and initial_end < asof_ms:
                        self._migrate_entry_coverage(o, asof_ms)
                        packet = o.get('entry_coverage')
                        blocked_reason = None
                        while o.get('closed') is None and not (packet and packet.get('complete')):
                            if asof_ms > o['initial_source_limit_ms']:
                                close_unverifiable(o, asof_ms, 'initial_source_limit',
                                                   o.get('coverage_reason') if o.get('coverage_reason') == 'initial_terminal_proof_missing' else 'trade_history_unavailable')
                                break
                            if packet and packet.get('page_count', 0) >= self.cfg.track_trade_page_ceiling:
                                close_unverifiable(o, asof_ms, 'initial_page_ceiling',
                                                   'trade_page_ceiling')
                                break
                            blocked_reason = fetch_block()
                            if blocked_reason is not None:
                                break
                            extra += 1
                            requests_for_item += 1
                            packet = self._entry_page(o, asof_ms)
                            if (o.get('closed') is None and not packet['complete'] and
                                    packet['page_count'] >= self.cfg.track_trade_page_ceiling):
                                close_unverifiable(o, asof_ms, 'initial_page_ceiling',
                                                   'trade_page_ceiling')
                                break
                        if o.get('closed') is None:
                            if not o.get('initial_coverage_done'):
                                mark_pending(blocked_reason or 'initial_pagination_incomplete')
                    # Nada de una vela anterior a la observación se usa mientras
                    # el comienzo del recorrido no tenga evidencia verificable.
                    initial_done = (not needs_initial or
                                    int(o.get('last_candle', opened - 1)) >= initial_end)
                    if (o.get('closed') is None and not initial_done
                            and asof_ms > o['initial_source_limit_ms']):
                        # Un paquete persistido puede decir "complete" y fallar
                        # la validación del tracker. La fuente ya no se recupera.
                        close_unverifiable(o, asof_ms, 'initial_source_limit', o['coverage_reason'])
                    if o.get('closed') is None and initial_done:
                        deadline = o['market_deadline_ms']
                        target_close = (min(asof_ms, deadline) // CANDLE_MS) * CANDLE_MS - 1
                        try:
                            bars = self._candle_map(klines_by_symbol.get(o['symbol'], []), asof_ms)
                        except ApiError:
                            # Un fallo de la caché no reemplaza el intento terminal.
                            if not terminal_pass:
                                raise
                            bars = {}
                        last_download_start = None
                        while o.get('closed') is None:
                            start = int(o['last_candle']) + 1
                            contiguous = self._contiguous(bars, start, target_close)
                            advance(o, contiguous, asof_ms, track_hours,
                                    coverage_asof_ms=asof_ms)
                            if o.get('closed') is not None or int(o['last_candle']) >= target_close:
                                break
                            start = int(o['last_candle']) + 1
                            if last_download_start == start:
                                mark_pending(o['coverage_reason'])
                                break
                            blocked_reason = fetch_block()
                            if blocked_reason is not None:
                                mark_pending(blocked_reason)
                                break
                            count = max(1, min(1000, (target_close - start + 1) // CANDLE_MS))
                            extra += 1
                            requests_for_item += 1
                            last_download_start = start
                            downloaded = self.client.get('/fapi/v1/klines', expect=list,
                                symbol=o['symbol'], interval='5m', startTime=start,
                                endTime=target_close, limit=count)
                            new_bars = self._candle_map(downloaded, asof_ms)
                            bars.update(new_bars)
                            klines_by_symbol[o['symbol']] = [bars[t] for t in sorted(bars)]
                            if start not in new_bars:
                                mark_pending('candles_unavailable')
                                break
                    elif o.get('closed') is None and initial_end < asof_ms:
                        needs_more = True
            except RateLimited:
                paused_here = True
                allow_fetch = False
                mark_pending('api_pause')
            except (ApiError, ValueError, TypeError, KeyError, IndexError, ArithmeticError) as error:
                if isinstance(error, ArithmeticError):
                    # Discard a partial mutation if arithmetic failed mid-page.
                    o.clear()
                    o.update(before)
                unavailable.add(o['symbol'])
                mark_pending('provider_data_error')
                log.debug('Cobertura aplazada de %s: %s', o['symbol'], type(error).__name__)
            previous_packet = before.get('entry_coverage') or {}
            packet = o.get('entry_coverage') or {}
            progressed = ((o['last_candle'] is not None and before['last_candle'] is not None
                           and o['last_candle'] > before['last_candle'])
                          or packet.get('trade_count', 0) > previous_packet.get('trade_count', 0)
                          or (packet.get('complete') and not previous_packet.get('complete')))
            attempted = requests_for_item > int(paused_here)
            if attempted:
                o['last_attempt_ms'] = asof_ms
            if progressed:
                o.update(recovery_attempts=0, next_retry_ms=None, last_progress_ms=asof_ms)
            elif attempted and not paused_here and o.get('closed') is None and o.get('coverage_pending'):
                reason = o['coverage_reason']
                if self._api_paused():
                    mark_pending('api_pause')
                elif terminal_pass:
                    close_unverifiable(o, asof_ms, 'recovery_deadline', reason)
                    needs_more = False
                else:
                    attempts = o.get('recovery_attempts', 0) + 1
                    delay_minutes = min(30, 2 ** min(5, attempts - 1))
                    o.update(recovery_attempts=attempts, next_retry_ms=asof_ms + delay_minutes * 60_000)
            if needs_more:
                deferred += 1
            if o != before:
                self.store.update_outcome(o)
                if o.get('closed') is not None and self.telegram:
                    self.telegram.send(outcome_message(o))
            # Si no se pudo reservar ni una consulta por el presupuesto global,
            # empezar el siguiente pase aquí. Las otras filas en caché sí se usan.
            if (needs_more and o.get('coverage_reason') == 'request_budget'
                    and requests_for_item == 0 and allow_fetch
                    and self.cfg.track_max > 0 and extra >= self.cfg.track_max):
                cursor_can_move = False
            if cursor_can_move:
                self._tracking_after = key
            if paused_here:
                allow_fetch = False
        self.tracking_metrics = dict(tracking_requests=extra, tracking_deferred=deferred,
                                     tracking_request_budget=self.cfg.track_max)
        return self.store.count_open()

    def scan_once(self):
        started = self._clock()
        self.refresh_universe()
        now_ms = self.client.now_ms()
        tickers = {x['symbol']: x for x in self.client.get('/fapi/v1/ticker/24hr', expect=list)
                   if x.get('symbol') in self.symbols}
        premium = {}
        for x in self.client.get('/fapi/v1/premiumIndex', expect=list):
            try:
                premium[x['symbol']] = dict(funding=float(x['lastFundingRate']) * 100, mark=float(x['markPrice']),
                                            next=int(x.get('nextFundingTime') or 0) or None)
            except (KeyError, TypeError, ValueError):
                continue
        try:
            btc_day = float(tickers['BTCUSDT']['priceChangePercent'])
        except (KeyError, TypeError, ValueError):
            btc_day = None
        chosen = self.pick(tickers, now_ms)
        rows, errors, last_error, klines_by_symbol = [], 0, '', {}
        completed, attempted, paused = 0, 0, False
        for s in chosen:
            attempted += 1
            try:
                asof_ms = self.client.now_ms()
                klines = self.client.get('/fapi/v1/klines', expect=list, symbol=s, interval='5m', limit=150)
                klines = self._closed_snapshot(klines, asof_ms)
                klines_by_symbol[s] = klines
                row = self.analyze_symbol(s, klines, tickers[s], premium.get(s, {}), btc_day, asof_ms)
                if row:
                    row['data_complete'] = True
                    row['actionable'] = True
                    row['track_hours'] = self.cfg.track_hours
                    rows.append(row)
                completed += 1
            except RateLimited as e:
                paused = True
                last_error = f'{s}: {e}'
                break  # conservar y persistir todo lo completado antes de la pausa
            except Exception as e:  # un símbolo defectuoso no detiene el barrido
                errors += 1
                last_error = f'{s}: {type(e).__name__}'
                log.debug('Fallo analizando %s', s, exc_info=True)
        rows.sort(key=lambda r: r['score'], reverse=True)
        fresh = self.store.save_signals(rows, self.cfg.retention_days)
        alerts = []
        for r in fresh:
            if r['status'] != CONFIRMED:
                continue
            outcome_signal = dict(r, recovery_grace_hours=self.cfg.recovery_grace_hours)
            if not self.store.open_outcome(outcome_signal):
                # Otra vela de la misma caída actualiza el radar/historial sin
                # inflar la muestra con seguimientos solapados del mismo símbolo.
                continue
            cooled = self._clock() - self.last_alert.get(r['symbol'], 0) >= self.cfg.alert_cooldown_min * 60
            if r['score'] >= self.cfg.alert_min_score and cooled:
                self.last_alert[r['symbol']] = self._clock()
                alerts.append(r)
        api_state = self.client.snapshot()
        paused = paused or api_state.get('pause_until', 0) > self._clock()
        tracking = self.track(klines_by_symbol, self.client.now_ms(), allow_fetch=not paused)
        api_state = self.client.snapshot()
        paused = paused or api_state.get('pause_until', 0) > self._clock()
        current_ms = self.client.now_ms()
        for row in rows:
            age = current_ms - int(row.get('observed', 0))
            row['actionable'] = not paused and 0 <= age <= max(180_000, self.cfg.scan_seconds * 3000)
        if paused and not last_error:
            last_error = api_state.get('pause_reason', '') or 'API en pausa'
        status = 'Parcial (pausa API)' if paused else ('Parcial' if errors else 'Conectado')
        self._publish(status=status, rows=rows, updated=self._clock(),
                      universe=len(self.symbols), scanned=completed, attempted=attempted,
                      selected=len(chosen), partial=paused or bool(errors), api_paused=paused,
                      errors=errors, last_error=last_error, **self.tracking_metrics,
                      btc=btc_day, scan_ms=int((self._clock() - started) * 1000), tracking=tracking)
        if self.telegram:
            for r in alerts:  # fuera de la transacción y después de publicar el estado
                self.telegram.send(signal_message(r, scan_complete=bool(r.get('actionable'))))
        if self._clock() - self.last_optimize > 86400:
            self.store.optimize()
            self.last_optimize = self._clock()
        log.info('Barrido: %d/%d analizados, %d resultados, %d errores, peso %s', completed, len(chosen),
                 len(rows), errors, api_state.get('used_weight_1m'))
        return rows

    def run(self, stop):
        """Bucle principal; termina limpiamente cuando se activa el evento `stop`."""
        while not stop.is_set():
            try:
                self.scan_once()
            except RateLimited as e:
                self._publish(status='API en pausa', partial=True, api_paused=True, errors=0, scanned=0, attempted=0,
                              selected=0, last_error=str(e))
            except Exception as e:
                detail = str(e) if isinstance(e, ApiError) else type(e).__name__
                log.warning('Barrido fallido: %s', detail)
                self._publish(status='Sin conexión', rows=[], partial=True, api_paused=False,
                              errors=1, scanned=0, attempted=0,
                              selected=0, last_error=detail)
            delay = max(self.cfg.scan_seconds, min(3600, self.client.snapshot().get('pause_until', 0) - self._clock()))
            with self.lock:
                self.state['next_scan'] = self._clock() + delay
                self.state['version'] += 1
            stop.wait(delay)
