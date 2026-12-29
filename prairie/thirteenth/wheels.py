"""Exact displacement and momentum in identical discrete flywheels."""
from itertools import permutations, combinations
from functools import lru_cache
from collections import deque
from pathlib import Path
import csv
import sys

BASE = Path(__file__).resolve().parent


def publish(tables, folder):
    """Only write to a new output folder. Never replace archived tables."""
    folder = Path(folder)
    folder.mkdir()
    for name, rows in tables.items():
        with (folder / name).open("x", newline="", encoding="utf8") as f:
            csv.writer(f, lineterminator="\n").writerows(rows)


@lru_cache(None)
def edges(n):
    return tuple(combinations(range(n), 2))


@lru_cache(None)
def graph(n, mask):
    g = [set() for i in range(n)]
    for bit, (i, j) in enumerate(edges(n)):
        if mask & (1 << bit):
            g[i].add(j)
            g[j].add(i)
    return tuple(tuple(sorted(row)) for row in g)


def distance(g, start):
    d = [-1] * len(g)
    d[start] = 0
    queue = deque([start])
    while queue:
        i = queue.popleft()
        for j in g[i]:
            if d[j] < 0:
                d[j] = d[i] + 1
                queue.append(j)
    return tuple(d)


@lru_cache(None)
def graphs(n=6):
    """Keep the least mask in each connected orbit under relabeling."""
    es = edges(n)
    key = {a: 1 << i for i, a in enumerate(es)}
    maps = [tuple(key[tuple(sorted((p[i], p[j])))] for i, j in es)
            for p in permutations(range(n))]
    remaining = set(range(1 << len(es)))
    out = []
    for v in range(1 << len(es)):
        if v not in remaining:
            continue
        bits = [i for i in range(len(es)) if v & (1 << i)]
        copies = {sum(f[i] for i in bits) for f in maps}
        assert min(copies) == v
        remaining.difference_update(copies)
        if min(distance(graph(n, v), 0)) == 0:
            out.append(v)
    assert not remaining
    return tuple(out)


def placements(g, a):
    """The experimenter labels one direct and one indirect port after wiring."""
    d = distance(g, a)
    for b, db in enumerate(d):
        if db < 2:
            continue
        for c in g[b]:
            for e in range(len(g)):
                if e != b and e != a and e not in g[b]:
                    yield b, c, e


def layers(g, d, c, e):
    yield "all"
    if d[c] == d[e]:
        yield "radius"
        if len(g[c]) == len(g[e]):
            yield "matched"


def at_rest(n, fired=()):
    return (0,) * n, tuple(1 if i in fired else 2 for i in range(n)), 2


def advance(g, x, v, q):
    """First move, then exchange momentum. All coordinates share denominator q."""
    n = len(g)
    u = tuple((n - len(nb)) * v[i] + sum(v[j] for j in nb)
              for i, nb in enumerate(g))
    assert sum(u) == n * sum(v)
    return tuple(n * (a + b) for a, b in zip(x, v)), u, n * q


def contact(g, a, limit=128, count=48):
    """First strict crossing time of every pair and clearance. 0 means censored."""
    n = len(g)
    state = at_rest(n, (a,))
    when = {ij: [0] * count for ij in edges(n)}
    full = {ij: 0 for ij in edges(n)}
    for t in range(1, limit + 1):
        x, v, q = state = advance(g, *state)
        for ij in edges(n):
            i, j = ij
            k = min(count, (16 * abs(x[i] - x[j]) - 1) // q)
            if k > full[ij]:
                when[ij][full[ij]:k] = [t] * (k - full[ij])
                full[ij] = k
    return {**when, **{(j, i): w for (i, j), w in when.items()}}


def select(u, v):
    """Two first break times. Return remaining port index, time. No graph input."""
    if u == v:
        return (2 if u else 3), u
    if not u or (v and v < u):
        return 0, v
    return 1, u


def flip(k):
    return 1 - k if k < 2 else k
