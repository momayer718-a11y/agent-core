"""Look only at coordinates that are unreachable by fruit under D and S.

All views and actions are read from the original public archive. The four
half-planes are descriptive features of those views. No action is fed back.
"""
from dataclasses import dataclass
from fractions import Fraction as F
from statistics import mean, median

from loam.surface import require
from . import review as r

BOARD = frozenset(range(100))
LEFT = frozenset(i for i in BOARD if i % 10 < 5)
TOP = frozenset(range(50))
HALVES = dict(L=LEFT, R=BOARD-LEFT, T=TOP, B=BOARD-TOP)
TIMES = range(1, 5)


def weather(s, g):
    order = r.world.rain(s, g)
    require(len(order) == 100 and frozenset(order) == BOARD
            and order == r.world.rng('weather', s, g).sample(range(100), 100),
            'not original weather')
    return order


def guaranteed(s, g):
    return frozenset(weather(s, g)[50 + 18:])


def bias(inside, outside, selected):
    require(inside and outside and not (inside & outside), 'need both groups')
    return F(len(inside & selected), len(inside)) - F(len(outside & selected), len(outside))


def dominant(fruit):
    counts = {k: len(fruit & half) for k, half in HALVES.items()}
    return ''.join(k for k, v in counts.items() if v == max(counts.values()))


@dataclass(frozen=True)
class Observation:
    name: str
    opened_in: int
    opened_out: int
    area: int
    actual: F
    halves: str
    geometric: F
    fruit_in: int


@dataclass(frozen=True)
class Pair:
    block: int
    gen: int
    charge: int
    original: int
    inside: int
    d: Observation
    s: Observation

    @property
    def diff(self):
        return self.d.actual - self.s.actual

    @property
    def geometry(self):
        return self.d.geometric - self.s.geometric


def observation(t, a, z, atlas):
    k = t['case']['id']
    f, y = r.fruits(t), r.picks(t)
    require(len(f) == 18 and len(y) <= 50 and not z & f, 'impossible tail')
    i, o = z & a, z - a
    halves = dominant(f)
    geo = mean(bias(i, o, HALVES[h]) for h in halves)
    b = bias(i, o, y)
    # Cross-multiply independent bitmap counts. Do not round before comparisons.
    mask = sum(1 << p for p in z)
    chosen = int(atlas[k]['shape'], 16)
    source = int(atlas[k[:3]+'F0']['shape'], 16)
    n = (source & mask).bit_count()
    inner = (source & chosen & mask).bit_count()
    all_hits = (chosen & mask).bit_count()
    require(n == len(i) and b * n * (32-n) == 32*inner - n*all_hits
            and not int(atlas[k]['fruit'], 16) & mask, 'bitmap tail mismatch')
    return Observation(k, len(y & i), len(y & o), len(y), b, halves, geo, len(f & a))


def pairs(h, atlas):
    result = []
    for s in r.SEEDS:
        a = r.picks(h[r.key(s, 'D', 0)])
        require(0 < len(a) <= 50, 'invalid founder')
        for g in TIMES:
            z = guaranteed(s, g)
            d, u = [h[r.key(s, arm, g)] for arm in 'DS']
            require(all(d['case'][k] == u['case'][k] for k in ('seed', 'gen', 'cost', 'model'))
                    and r.crop(d, ()) == r.fruits(u) == r.crop(u, ())
                    and r.crop(d, r.picks(h[d['case']['parent']])) == r.fruits(d),
                    'unmatched D and S')
            result.append(Pair(s+1, g, d['view']['cost'], len(a), len(z & a),
                               observation(d, a, z, atlas), observation(u, a, z, atlas)))
    require(len(result) == 128, 'missing pair')
    return result


def signs(values):
    return tuple(sum((v > 0) - (v < 0) == t for v in values) for t in (1, -1, 0))


def cycles(data, attr='diff'):
    by = {(p.block, p.gen): getattr(p, attr) for p in data}
    require(len(by) == len(data) == 128, 'four times needed')
    return {s: ''.join('+' if by[s, g] > 0 else '-' if by[s, g] < 0 else '0' for g in TIMES)
            for s in range(1, 33)}


def summary(data, g):
    rows = [v for v in data if v.gen == g]
    deltas = [v.diff for v in rows]
    geo = [v.geometry for v in rows]
    return (len(rows), mean(v.d.actual for v in rows), mean(v.s.actual for v in rows),
            mean(deltas), median(deltas), signs(deltas), mean(geo), signs(geo))


def audit():
    h, atlas = r.book.replay(), r.atlas_masks()
    r.verify_sources(h, atlas)
    return pairs(h, atlas)


if __name__ == '__main__':
    data = audit()
    for g in TIMES:
        print(g, [round(float(t)*100, 3) if isinstance(t, F) else t for t in summary(data, g)])
    for attr in ('diff', 'geometry'):
        print(attr, cycles(data, attr))
