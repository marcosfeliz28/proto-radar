"""Binance simulado para pruebas locales y demostración sin red.

Uso: python -m tests.fake_binance [puerto]   y luego   RADAR_API_BASE=http://127.0.0.1:PUERTO python radar.py
"""
import argparse
import json
import time
import urllib.parse
from collections import deque
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from .scenarios import (
    DEMO_SCENARIOS, DEMO_START, STEP, candle_trades, demo_candles, flat,
    klines, pump_breakdown, pump_watch,
)

SYMBOLS = {
    # símbolo: (serie, cambio 24h, funding, ajuste OI, ratio taker, días listado)
    'PUMPUSDT': (pump_breakdown, 31.0, 0.0100, 0.98, 0.85, 400),
    'WATCHUSDT': (pump_watch, 26.0, 0.0050, 1.02, 1.10, 400),
    'SQUEEZEUSDT': (pump_breakdown, 33.0, -0.2500, 1.20, 0.90, 400),
    'NEWUSDT': (pump_breakdown, 45.0, 0.0100, 0.97, 0.80, 2),
    'BTCUSDT': (lambda: (flat(150, 97000.0), None), 1.2, 0.0100, 1.0, 1.0, 2000),
    'ETHUSDT': (lambda: (flat(150, 3600.0), None), 0.8, 0.0100, 1.0, 1.0, 2000),
}


class DemoClock:
    def __init__(self, now_ms):
        self.set(now_ms)

    def set(self, now_ms):
        self.now_ms = now_ms

    def advance(self, milliseconds):
        self.set(self.now_ms + milliseconds)

    def __call__(self):
        return self.now_ms / 1000


def _int_param(query, name, default):
    return int(query.get(name, [default])[0])


def payload(path, q, now, *, scenario=None, start_ms=DEMO_START):
    names = DEMO_SCENARIOS if scenario == 'todos' else (scenario,)
    named = {DEMO_SCENARIOS[name]: name for name in names if name is not None}
    symbols = (
        {**{symbol: SYMBOLS['PUMPUSDT'] for symbol in named}, 'BTCUSDT': SYMBOLS['BTCUSDT']}
        if named else SYMBOLS
    )
    s = q.get('symbol', [''])[0]
    end = now - now % STEP  # la última vela cerrada termina en el último múltiplo de 5 min
    if path == '/fapi/v1/time':
        return {'serverTime': now}
    if path == '/fapi/v1/exchangeInfo':
        return {'symbols': [dict(symbol=k, status='TRADING', contractType='PERPETUAL', quoteAsset='USDT',
                                 onboardDate=now - v[5] * 86_400_000,
                                 filters=[dict(filterType='PRICE_FILTER', tickSize='0.0001')]) for k, v in symbols.items()]}
    if path == '/fapi/v1/ticker/24hr':
        return [dict(symbol=k, priceChangePercent=str(v[1]), quoteVolume='50000000', closeTime=now,
                     highPrice=str(max(v[0]()[0]) * 1.001), lowPrice=str(min(v[0]()[0]) * 0.999),
                     lastPrice=str(v[0]()[0][-1])) for k, v in symbols.items()]
    if path == '/fapi/v1/premiumIndex':
        return [dict(symbol=k, lastFundingRate=str(v[2] / 100), markPrice=str(v[0]()[0][-1]),
                     nextFundingTime=now + 3 * 3_600_000) for k, v in symbols.items()]
    if s not in symbols:
        return None
    closes, volumes = symbols[s][0]()
    if path in ('/fapi/v1/klines', '/fapi/v1/aggTrades'):
        start = _int_param(q, 'startTime', 0)
        stop = _int_param(q, 'endTime', now)
        limit = max(1, min(1000, _int_param(q, 'limit', 500)))
        bars = (demo_candles(named[s], start_ms, now) if s in named
                else klines([*closes, closes[-1]], end + STEP,
                            [*volumes, volumes[-1]] if volumes else None))
        if path == '/fapi/v1/klines':
            matches = [bar for bar in bars if start <= bar[0] <= stop and bar[6] < now]
            return matches[:limit] if 'startTime' in q else matches[-limit:]
        cursor = _int_param(q, 'fromId', 0)
        matches = [trade for bar in bars for trade in candle_trades(bar)
                   if start <= trade['T'] <= min(now, stop) and trade['a'] >= cursor]
        return (matches[-limit:] if not {'startTime', 'endTime', 'fromId'}.intersection(q)
                else matches[:limit])
    if path == '/futures/data/openInterestHist':
        return [dict(sumOpenInterest=str(1000 * (1 + (symbols[s][3] - 1) * i / 12)), sumOpenInterestValue='25000000')
                for i in range(13)]
    if path == '/futures/data/takerlongshortRatio':
        return [dict(buySellRatio=str(symbols[s][4]))] * 3
    if path == '/fapi/v1/ticker/bookTicker':
        return dict(bidPrice=str(closes[-1] * 0.9989), askPrice=str(closes[-1] * 0.9991))
    if path in ('/fapi/v1/ticker/price', '/fapi/v2/ticker/price'):
        return dict(price=str(closes[-1] * 0.999))
    return None


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def date_time_string(self, timestamp=None):
        return super().date_time_string(self.server.clock())

    def do_GET(self):
        url = urllib.parse.urlparse(self.path)
        now = round(self.server.clock() * 1000)
        self.server.requests.append(url.path)
        if (self.server.scenario in ('pausa', 'todos')
                and url.path == '/fapi/v1/ticker/24hr'
                and self.server.start_ms + STEP <= now < self.server.start_ms + STEP + 60_000):
            self.reply(429, {'msg': 'pausa simulada'}, retry_after=180)
            return
        try:
            data = payload(url.path, urllib.parse.parse_qs(url.query), now,
                           scenario=self.server.scenario, start_ms=self.server.start_ms)
        except ValueError:
            self.reply(400, {'msg': 'invalid integer parameter'})
            return
        self.reply(200 if data is not None else 404, data if data is not None else {'msg': 'not found'})

    def reply(self, status, data, retry_after=None):
        body = json.dumps(data).encode()
        self.send_response(status)
        self.send_header('Content-Type', 'application/json')
        self.send_header('Content-Length', str(len(body)))
        self.send_header('X-MBX-USED-WEIGHT-1M', '42')
        if retry_after is not None:
            self.send_header('Retry-After', str(retry_after))
        self.end_headers()
        self.wfile.write(body)


def make(port=0, *, clock=None, scenario=None, start_ms=DEMO_START):
    server = ThreadingHTTPServer(('127.0.0.1', port), Handler)
    server.clock = clock if clock is not None else time.time
    server.scenario = scenario
    server.start_ms = start_ms
    # Bounded request trace, also used to verify pauses over HTTP.
    server.requests = deque(maxlen=4096)
    return server


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description='Binance simulado en loopback')
    parser.add_argument('port', type=int, nargs='?', default=8799)
    parser.add_argument('--escenario', choices=[*DEMO_SCENARIOS, 'todos'])
    args = parser.parse_args()
    start_ms = int(time.time() * 1000) // STEP * STEP
    with make(args.port, scenario=args.escenario, start_ms=start_ms) as server:
        print(f'Binance simulado en http://127.0.0.1:{server.server_port}', flush=True)
        server.serve_forever()
