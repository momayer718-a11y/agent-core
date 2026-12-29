"""Finite matching dynamics. A board p is an involution without fixed points."""
from collections import Counter
from itertools import combinations
from math import factorial
from fractions import Fraction


def pairings(n):
    p = [-1] * n

    def rec(free):
        if not free:
            yield tuple(p)
            return
        a, *rest = free
        for i, b in enumerate(rest):
            p[a], p[b] = b, a
            yield from rec(rest[:i] + rest[i+1:])

    yield from rec(list(range(n)))


def edges(p):
    return [(i, j) for i, j in enumerate(p) if i < j]


def close(p, a, b):
    if p[a] == b:
        return p
    q = list(p)
    q[a], q[b], q[p[a]], q[p[b]] = b, a, p[b], p[a]
    return tuple(q)


def play(p, seq):
    for e in seq:
        p = close(p, *e)
    return p


def trace(p, seq):
    states = [edges(p)]
    for a, b in seq:
        seen = int(p[a] == b)
        p = close(p, a, b)
        states.append([[a, b], seen, edges(p)])
    return states


def through(n, seq):
    # Keep independent input sockets n,...,2n-1 open.
    q = play(tuple(range(n, 2*n)) + tuple(range(n)), seq)
    return sum(i >= n for i in q[:n])


def switches(p):
    for (i, j), (k, l) in combinations(edges(p), 2):
        for m in (k, l):
            q = close(p, i, m)
            if q > p:
                yield q


def rename(p, f):
    q = [-1]*len(p)
    for i, j in enumerate(p):
        q[f[i]] = f[j]
    return tuple(q)


def shapes(boards):
    n = len(boards[0])
    group = [[(i*s + t) % n for i in range(n)] for s in (1, -1) for t in range(n)]
    ids, blocks = {}, []
    for p in boards:
        if p not in ids:
            orbit = sorted({rename(p, g) for g in group})
            ids.update((q, len(blocks)) for q in orbit)
            blocks.append(orbit)
    assert len(ids) == len(boards)
    return ids, blocks


def overlay(p, q):
    # Multiset of alternating half-cycle lengths. Here n <= 12.
    used = 0
    parts = []
    for i in range(len(p)):
        if (used >> i) & 1:
            continue
        j, k = i, 0
        while True:
            used |= (1 << j) | (1 << p[j])
            j = q[p[j]]
            k += 1
            if j == i:
                break
        parts.append(str(k))
    return ''.join(sorted(parts))


def law(boards, mass, tapes):
    # Counts for one particular destination, after hiding a uniform placement.
    n = len(boards[0])
    stabilizer = factorial(n) // len(boards)
    sphere = Counter(overlay(boards[0], q) for q in boards)
    kernel = {}
    for key, vol in sphere.items():
        num = mass[key] * stabilizer
        assert num % vol == 0
        kernel[key] = num // vol
    den = factorial(n) * tapes
    assert sum(kernel[k] * sphere[k] for k in sphere) == den
    return dict(den=den, volume=sphere, counts=mass, kernel=kernel)


def tables(blocks, *laws):
    out = [[] for _ in laws]
    for b in blocks:
        bins = [[overlay(b[0], q) for q in t] for t in blocks]
        for table, spec in zip(out, laws, strict=True):
            w = spec['kernel']
            row = [sum(w[k] for k in col) for col in bins]
            assert sum(row) == spec['den']
            table.append(row)
    return out


def tvnum(row, other):
    return sum(x-y for x, y in zip(row, other, strict=True) if x > y)


def compare(a, b):
    return 'more' if a > b else 'less' if a < b else 'equal'


def accuracy(num, den):
    return str((1 + Fraction(num, den))/2)
