import sys, tempfile, os, dataclasses
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', '..', 'app'))
from protoradar.config import Config
from protoradar.storage import Store
from protoradar.scanner import Scanner
from protoradar.tracker import CANDLE_MS

BASE = 1_800_000_000_000
HOUR = 3_600_000

class Fake:
    def __init__(self, n_trades=0, missing=None):
        self.t = BASE; self.n = n_trades; self.missing = missing; self.calls = {}
    def clock(self): return self.t / 1000
    def now_ms(self): return self.t
    def snapshot(self): return dict(pause_until=0)
    def get(self, path, expect=None, **p):
        self.calls[path] = self.calls.get(path, 0) + 1
        if path == '/fapi/v1/aggTrades':
            first = p.get('fromId', 0)
            out = []
            for i in range(first, min(first + p['limit'], self.n)):
                out.append(dict(a=i, T=self.start + (i * (self.end - self.start)) // max(1, self.n), p='100'))
            return out
        if path == '/fapi/v1/klines':
            out = []; s = p['startTime'] // CANDLE_MS * CANDLE_MS
            if s < p['startTime']: s += CANDLE_MS
            while s + CANDLE_MS - 1 <= p['endTime'] and len(out) < p['limit']:
                idx = (s - BASE) // CANDLE_MS
                if idx != self.missing:
                    out.append([s, '100', '101', '99', '100', '1', s + CANDLE_MS - 1, '1'])
                s += CANDLE_MS
            return out
        raise AssertionError(path)

def run(n_trades, missing, track_hours, offset, hours, step_ms):
    d = tempfile.mkdtemp(); store = Store(os.path.join(d, 'r.db')); store.init()
    cfg = dataclasses.replace(Config(), track_hours=track_hours)
    fake = Fake(n_trades, missing)
    sc = Scanner(cfg, fake, store); sc._api_paused = lambda: False
    opened = BASE + offset
    fake.start = opened; fake.end = (opened // CANDLE_MS + 1) * CANDLE_MS - 1
    assert store.open_outcome(dict(symbol='T', candle=BASE - 1, live=100., stop=105., observed=opened, score=80,
        targets=[95., 90., 85.], cost_pct=.14, rr_target=2, status='CONFIRMACION TECNICA', track_hours=track_hours))
    marks = {}
    while fake.t < BASE + hours * HOUR:
        fake.t += step_ms
        sc.track({}, fake.t)
        o = store.outcomes()[0]
        h = (fake.t - BASE) / HOUR
        for m in (3, 26, 49, 80):
            if h >= m and m not in marks:
                marks[m] = (o['result'], o.get('data_quality'), o.get('coverage_reason'), dict(fake.calls))
    o = store.outcomes()[0]
    return marks, (o['result'], o.get('data_quality'), o.get('coverage_reason'), o.get('metric_valid'),
                   (o.get('entry_coverage') or {}).get('page_count'), fake.calls, store.count_open())

print('N1 vela 3 ausente, TRACK_HOURS=1, 80 h:', run(0, 3, 1, 0, 80, HOUR)[1])
for n in (19_999, 20_000, 20_001):
    marks, final = run(n, None, 24, 1000, 50, 60_000)
    print('N2', n, 'a 3h', marks[3][:3], 'a 26h', marks[26][:3], 'final 50h', final[:5], final[5])
