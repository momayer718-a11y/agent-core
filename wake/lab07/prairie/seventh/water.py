"""Steady flow and loss of suspended grains on connected, simple graphs."""
from collections import defaultdict, Counter
from fractions import Fraction as R
from itertools import pairwise
import json

Q = R(1, 3)
N = 48


def edge(x, y):
    return (x, y) if x < y else (y, x)


def trace(path):
    return tuple(edge(x, y) for x, y in pairwise(path))


def mesh(w, h):
    return tuple((i, j) for i in range(w*h)
                 for j in (i+1, i+w)
                 if j < w*h and (j == i+w or j % w))


def shortest(n, edges):
    adjacent = [[] for _ in range(n)]
    for u, v in edges:
        adjacent[u].append(v)
        adjacent[v].append(u)
    for s in range(n):
        todo, d = [(s,)], {s: 0}
        for path in todo:
            u = path[-1]
            if s < u:
                yield path
            for v in sorted(adjacent[u]):
                if d.setdefault(v, len(path)) == len(path):
                    todo.append(path+(v,))


def inverse(n, edges, opened, gain=2):
    # Ground the last vertex. Columns of the inverse give pressures for
    # separate unit injections into that common drain.
    m = n - 1
    a = [[R(0)]*m + [R(i == j) for j in range(m)] for i in range(m)]
    for e in edges:
        g = gain if e in opened else 1
        u, v = e
        a[u][u] += g
        if v < m:
            a[u][v] -= g
            a[v][u] -= g
            a[v][v] += g
    for i in range(m):
        pivot = a[i][i]
        a[i] = [x/pivot for x in a[i]]
        for j in range(m):
            k = a[j][i]
            if i != j and k:
                a[j] = [x-k*y for x, y in zip(a[j], a[i])]
    return [row[m:]+[R(0)] for row in a] + [[R(0)]*n]


def route(edges, opened, inv, s, t, gain=2):
    """Return signed currents and mass by number of edges BEFORE crossing."""
    pr = [row[s]-row[t] for row in inv]
    n = len(pr)
    signed, hist = {}, {}
    outgoing = [[] for _ in pr]
    out, inc = [R(0)]*n, [R(0)]*n
    for e in edges:
        u, v = e
        f = signed[e] = (pr[u]-pr[v])*(gain if e in opened else 1)
        if not f:
            hist[e] = ()
            continue
        if f < 0:
            u, v, f = v, u, -f
        outgoing[u].append((v, e, f))
        out[u] += f
        inc[v] += f
    mass = [defaultdict(R) for _ in pr]
    mass[s][0] = R(1)
    for u in sorted(range(n), key=pr.__getitem__, reverse=True):
        assert out[u]-inc[u] == (u == s)-(u == t)
        assert sum(mass[u].values()) == inc[u]+(u == s)
        for v, e, f in outgoing[u]:
            share = f/out[u]
            values = [R(0)]*(max(mass[u])+1)
            for k, w in mass[u].items():
                values[k] = w*share
                mass[v][k+1] += values[k]
            assert sum(values) == f
            hist[e] = tuple(values)
    # Conservation by depth gives conservation of grains for every q.
    for k in range(n):
        crossing = sum(a[k] for a in hist.values() if k < len(a))
        assert crossing == sum(v for d, v in mass[t].items() if d > k)
    return signed, hist


def deposited(h, q=Q):
    r = R(0)
    for x in reversed(h):
        r = x + (1-q)*r
    return r*q


def relation(f0, f1):
    if not f0:
        return 'new' if f1 else 'dry'
    if not f1:
        return 'lost'
    return 'same' if f0*f1 > 0 else 'reversed'


def sign(x):
    return '+' if x > 0 else '-' if x < 0 else '='


def flags(f0, f1, p0, p1):
    gain = abs(f1)-abs(f0)
    dp = p1-p0
    win = N*dp > 1
    primary = gain > 0 and win
    # X ~ Binomial(48, p). B dies by round 3 if X=0, A if X<=1.
    risk = win and (1-p1)**(N-1)*(1+(N-1)*p1) > (1-p0)**N
    return {
        'all': True,
        'primary': primary,
        'short': N*dp < 1,
        'even': N*dp == 1,
        'long': win,
        'risk': risk,
        'water_only': gain > 0 and dp < 0,
        'opposite': gain < 0 and dp > 0,
        'underpaid': 0 < N*dp < 1,
        'risk_primary': risk and primary,
        'same_primary': primary and f0*f1 > 0,
        'same_water_only': gain > 0 and dp < 0 and f0*f1 > 0,
    }


class Counts:
    def __init__(self):
        self.edges = Counter()
        self.any = Counter()
        self.every = Counter()
        self.cross = Counter()
        self.directions = Counter()
        self.within = defaultdict(Counter)

    def add(self, rows):
        group = Counter()
        for f0, f1, p0, p1 in rows:
            d = relation(f0, f1)
            self.directions[d] += 1
            key = sign(abs(f1)-abs(f0))+sign(p1-p0)+sign(N*(p1-p0)-1)
            self.cross[d+' '+key] += 1
            yes = [k for k, v in flags(f0, f1, p0, p1).items() if v]
            self.within[d].update(yes)
            group.update(yes)
        self.edges.update(group)
        self.any.update(group.keys())
        self.every.update(k for k, c in group.items() if c == len(rows))

    def as_dict(self):
        return dict(edges=self.edges, cases_any=self.any, cases_every=self.every,
                    direction=self.directions, by_direction=dict(self.within),
                    flow_particle_life=self.cross)


def dump(obj):
    return json.dumps(obj, indent=2, ensure_ascii=False, sort_keys=True)+'\n'


def series(h):
    return ','.join(map(str, h)) or '.'
