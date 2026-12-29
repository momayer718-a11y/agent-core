"""Exact enumeration. Nodes are tuples of children ordered by size then tuple."""
from collections import defaultdict
from fractions import Fraction as F
from functools import cache
from itertools import combinations
from math import comb


def forests(pool, left, start=0):
    if left == 0:
        yield ()
        return
    for i in range(start, len(pool)):
        n, t = pool[i]
        if n > left:
            break
        for rest in forests(pool, left-n, i):
            yield (t,) + rest


def encode(t):
    return '(' + ''.join(map(encode, t)) + ')'


@cache
def y(t, x):
    return x + sum(arm(c, x) for c in t)


def arm(c, x):
    a = y(c, x)
    return a / (1+a)


def peak(t, x):
    return max(arm(c, x) for c in t)


def add(a, b):
    return tuple((a[i] if i < len(a) else 0) + (b[i] if i < len(b) else 0)
                 for i in range(max(len(a), len(b))))


def mul(a, b):
    c = [0]*(len(a)+len(b)-1)
    for i, u in enumerate(a):
        for j, v in enumerate(b):
            c[i+j] += u*v
    return tuple(c)


@cache
def poly(t):
    p, q = (0, 1), (1,)
    for child in t:
        u, v = poly(child)
        w = add(u, v)
        p, q = add(mul(p, w), mul(q, u)), mul(q, w)
    return p, q


def same(t, u):
    a, b = poly(t)
    c, d = poly(u)
    return mul(a, d) == mul(b, c)


def census():
    pool, hits = [], []
    lines = ['n,trees,pairs,bucket_pairs,nontrivial_classes,equal_pairs,peak_diff']
    for n in range(1, 15):
        layer = list(forests(pool, n-1))
        pool.extend((n, t) for t in layer)
        if n == 1:
            continue
        buckets = defaultdict(list)
        for t in layer:
            buckets[y(t, F(2))].append(t)
        candidates = count = diff = 0
        groups = defaultdict(set)
        for batch in buckets.values():
            for a, b in combinations(batch, 2):
                candidates += 1
                if same(a, b):
                    groups[a].add(b)
                    groups[b].add(a)
                    t, u = sorted((a, b), key=encode)
                    m, r = peak(t, F(1)), peak(u, F(1))
                    hits.append((n, max(m, r)/min(m, r), encode(t), encode(u), m, r, t, u))
                    count += 1
                    diff += m != r
        classes = {frozenset(g | {t}) for t, g in groups.items()}
        lines.append(f'{n},{len(layer)},{comb(len(layer),2)},{candidates},{len(classes)},{count},{diff}')
    hits.sort(key=lambda h: (h[0], -h[1], h[2], h[3]))
    rows = ['n,ratio,a,b,peak_a,peak_b']
    rows.extend(','.join(map(str, h[:6])) for h in hits)
    return hits, '\n'.join(lines)+'\n', '\n'.join(rows)+'\n'


if __name__ == '__main__':
    from pathlib import Path
    _, table, pairs = census()
    Path('counts.csv').write_text(table)
    Path('pairs.csv').write_text(pairs)
