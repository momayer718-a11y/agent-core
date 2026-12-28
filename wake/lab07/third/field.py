"""Third study: physical steps are -1 and +1. No external data."""
from collections import Counter
from functools import lru_cache
from itertools import accumulate, product
from pathlib import Path
from random import Random

HERE = Path(__file__).resolve().parent
MAPS = {
    307: (5, 1, 'KMB', 'TC'),
    419: (6, -1, 'BMK', 'CT'),
    523: (5, -1, 'MKB', 'CT'),
    631: (6, 1, 'BKM', 'TC'),
}
ORDER = [(s, 'O') for s in MAPS] + [
    (s, arm) for phase in (2, 3) for s, spec in MAPS.items() for arm in spec[phase]
]


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


@lru_cache(None)
def terrain(seed, d):
    rng = Random(seed)
    return tuple(30-3*abs(i-d)+rng.randint(-1, 1) for i in range(11))


def flip(p):
    return [-step for step in p]


def stamp(p):
    require(len(p) <= 10 and all(type(x) is int and abs(x) == 1 for x in p), 'steps')
    return Counter(accumulate(p))


def visible(p):
    return {x: min(3, n) for x, n in stamp(p).items()}


def scan(base, source, p):
    stamp(p)
    old, own = stamp(source), Counter()
    ys = []
    for t, x in enumerate(accumulate(p, initial=0)):
        if t:
            own[x] += 1
        ys.append(base[abs(x)] + 10*min(3, old[x]) + min(3, own[x]))
    return ys


def first(a, b):
    return next((i for i, (u, v) in enumerate(zip(a, b)) if u != v), None)


def sign(x):
    return (x > 0) - (x < 0)


def compare(p, q, y, z):
    require(len(y) == len(p)+1 and len(z) == len(q)+1, 'read count')
    cut = first([*p, 0], [*q, 0])
    n = len(p) if cut is None else cut
    t = first(y[:n+1], z[:n+1])
    kind = 'same' if cut is None else 'stop' if n == min(len(p), len(q)) else 'opposite'
    return dict(signal=t, remaining=None if t is None else 10-t,
                both_continue=t is not None and t < min(len(p), len(q)),
                decision=None if cut is None else cut+1, kind=kind,
                early=cut is not None and t is None,
                switch=sign(sum(p)) != sign(sum(q)), delta=y[-1]-z[-1])


def walk(base, old, body, stream, rule):
    p = []
    direction = body * stream[0]
    scores = [base[0] + 10*min(3, stamp(old)[0])]
    counts, own = stamp(old), Counter()
    x = 0
    for t, item in enumerate(stream):
        if rule == 'blind':
            direction = body * item
        elif t and scores[-1] < scores[-2]:
            direction = -direction
        x += direction
        p.append(direction)
        own[x] += 1
        scores.append(base[abs(x)] + 10*min(3, counts[x]) + min(3, own[x]))
    require(scan(base, old, p) == scores, 'walk mismatch')
    return p, scores


def pair(left, right):
    return compare(left[0], right[0], left[1], right[1])


def paths(n):
    for k in range(n+1):
        yield from product((-1, 1), repeat=k)


def earliest(base, a, b):
    # Breadth first. A read at step 10 cannot inform another move.
    for p in paths(10):
        if scan(base, a, p)[-1] != scan(base, b, p)[-1]:
            return len(p)
    return None
