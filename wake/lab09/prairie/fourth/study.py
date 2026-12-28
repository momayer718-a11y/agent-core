"""Finite census on an unbounded grid. No external inputs."""
import itertools as it
import json
import time
from collections import Counter

D = set(it.product(range(-1, 2), repeat=2)) - {(0, 0)}
BASE = {(0, 1), (1, 2), (2, 0), (2, 1), (2, 2)}


def step(s):
    hits = Counter((i+a, j+b) for i, j in s for a, b in D)
    return {x for x, n in hits.items() if n == 3 or n == 2 and x in s}


def shift(s, r, c):
    return {(i+r, j+c) for i, j in s}


def norm(s):
    return frozenset(shift(s, -min(i for i, j in s), -min(j for i, j in s)))


def shape(p, u, v):
    s = BASE
    for _ in range(p):
        s = step(s)
    return norm({(i*u, j*v) for i, j in s})


forms = {shape(*x) for x in it.product(range(4), [-1, 1], [-1, 1])}
assert len(forms) == 16


def parts(s):
    left = s.copy()
    while left:
        todo = [left.pop()]
        for i, j in todo:
            for a, b in D:
                x = i+a, j+b
                if x in left:
                    left.remove(x)
                    todo.append(x)
        yield set(todo)


def exits(end):
    found = []
    for g in parts(end):
        if len(g) != 5 or norm(g) not in forms:
            continue
        s, t = end, g
        for _ in range(4):
            s, t = step(s), step(t)
            assert len(s) <= 10000
            if t not in parts(s):
                break
        else:
            found.append(sorted(g))
    return sorted(found)


def flight(s, n):
    yield s
    for _ in range(n):
        s = step(s)
        assert len(s) <= 10000
        yield s


def inputs(k):
    p, q, u, d = k
    return set(shape(p, 1, 1)), shift(shape(q, u, -1), d+(16 if u < 0 else 0), 16)


def pair(k):
    a, b = inputs(k)
    first = None
    for i, (s, t, z) in enumerate(zip(*(flight(x, 80) for x in (a, b, a | b)))):
        if first is None and z != s | t:
            first = i
    out = exits(z)
    return dict(k=k, start=sorted(a | b), first=first, end=sorted(z),
                out=out, old=sum(set(g) in (s, t) for g in out))


def write(name, rows):
    start = time.monotonic()
    with open(name, 'x') as f:
        for row in rows:
            assert time.monotonic()-start < 900
            print(json.dumps(row, separators=(',', ':')), file=f)


if __name__ == '__main__':
    write('pairs.jsonl', map(pair, it.product(range(4), range(4), [1, -1], range(-10, 11))))
