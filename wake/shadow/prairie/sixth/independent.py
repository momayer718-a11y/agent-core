"""Holdout checks using individual contacts, explicit incoming votes and no bitset rule."""
from collections import Counter
from itertools import product
from random import Random

import ring


def random_case(n, q, seed, kind):
    rng = Random((((n*10+q)*100000)+seed)*10+kind)
    m, r = 5*q, 4*q
    weights = [rng.randrange(m+1) for _ in range(n)]
    if kind == 1:
        weights = [r]*n
    elif kind == 3:
        weights = [rng.randrange(r+1) for _ in range(n)]
        weights[rng.randrange(n)] = rng.randrange(r+1, m+1)
    start = [sum(1 << j for j in rng.sample(range(m), size)) for size in weights]
    if kind == 2:
        start = [(1 << (r+1))-1]+[0]*(n-1)
    edits = {}
    for t in range(1, 3*n):
        indices = rng.sample(range(m*n), rng.randrange(q))
        edits[t] = [(v//m, 1 << (v % m), rng.randrange(2)) for v in indices]
    return start, False, edits


def compare(n, q, spec):
    start, pooled, edits = spec
    m = 5*q
    bits = [1 << j for j in range(m)]
    traces = []
    for move in (0, 1):
        fast = ring.path(start, q, move, pooled, edits)
        state = [[int(bool(row & bit)) for bit in bits] for row in start]
        for t in range(1, 3*n+1):
            new = []
            for i in range(n):
                left = state[(i-1-move) % n]
                right = state[(i-move) % n]
                a, b = sum(left), sum(right)
                if pooled:
                    values = [int(a-u+b-v >= 4*q) for u, v in zip(left, right)]
                else:
                    values = [int(a-u >= 4*q or b-v >= 4*q) for u, v in zip(left, right)]
                actual = sum(bit for bit, value in zip(bits, values) if value)
                if actual != fast[t][i]:
                    raise AssertionError((n, q, move, t, i, actual, fast[t][i]))
                new.append(values)
            state = new
            for i, mask, value in edits.get(t, ()):
                for j in range(m):
                    if mask >> j & 1:
                        state[i][j] = value
        traces.append(fast)
    return traces


def collect():
    totals = Counter()
    rows = []
    for n, q in product(range(17, 33), range(2, 6)):
        for seed, kind in product((1709, 6113, 28351, 92041), range(4)):
            spec = random_case(n, q, seed, kind)
            a, b = compare(n, q, spec)
            tail = [t for t in range(2*n, 3*n+1) if a[t] != b[t]]
            rows.append(dict(n=n, q=q, seed=seed, kind=kind, diff=tail,
                             ones=sum(s.bit_count() for s in a[2*n])))
            totals['random_pairs'] += 1
            totals['tail_vectors'] += n+1
            totals['random_splits'] += bool(tail)
            totals['contact_checks'] += 2*3*n*n*5*q
        for name, spec in ring.designs(n, q).items():
            a, b = compare(n, q, spec)
            same = [t for t in range(2*n, 3*n+1) if (a[t][0] ^ b[t][0]) & 1 == 0]
            rows.append(dict(n=n, q=q, design=name, same=same, x=[ring.xbits(a), ring.xbits(b)]))
            totals[name+'_pairs'] += 1
            totals[name+'_fails'] += bool(same)
            totals['contact_checks'] += 2*3*n*n*5*q
    return dict(summary=dict(totals), rows=rows)
