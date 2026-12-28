"""Exact first passage from slip velocities. One specimen per trial."""
from fractions import Fraction as Q
from functools import lru_cache
from itertools import combinations, product
from time import process_time
from light import strokes, write

UNLOADED = (0, 0, 1)
LOADED = (Q(1, 4), Q(1, 2), 1)
RIGS = dict(step=UNLOADED, mass=(Q(1, 4), 0, 1), ramp=(0, Q(1, 2), 1),
            loaded=LOADED, wait=(Q(1, 4), Q(1, 2), 6))


def shortest(n):
    for flags in product((0, 1), repeat=n-1):
        up = [i for i, b in enumerate(flags, 1) if b]
        down = [i for i, b in enumerate(flags, 1) if not b]
        yield tuple(up + [n] + down[::-1])


def sign(v):
    return (v > 0) - (v < 0)


def from_rest(h, g, b):
    # slip derivative with a sticking test, g = empty body acceleration
    return -sign(g) * max(abs(g) - b, 0) * h


def evolve(w, h, g, b):
    """Monotone displacement pieces and final slip during one ramp or plateau."""
    if w == 0:
        end = from_rest(h, g, b)
    else:
        slope = -sign(w)*b - g
        end = w + slope*h
        if w*end < 0:
            t = -w / slope
            tail = from_rest(h-t, g, b)
            return (w*t/2, tail*(h-t)/2), tail
    return ((w+end)*h/2,), end


@lru_cache(maxsize=65536)
def leg(w, v, d, b, tau, pause):
    # Exact arithmetic even when the cruise lasts an integer time.
    points = []
    if tau:
        a = Q(v) / tau
        profile = ((tau, a), (d-tau, 0), (tau, -a))
    else:
        w -= v
        profile = ((Q(d), 0),)
    for h, g in profile:
        delta, w = evolve(w, h, g, b)
        points.extend(delta)
    if not tau:
        w += v
    delta, w = evolve(w, Q(pause), 0, b)
    points.extend(delta)
    return tuple(t for t in points if t), w


def trace(order, rig, friction):
    mass, tau, dwell = rig
    b = (1+mass) * friction
    pieces = []
    w = Q(0)
    path = strokes(order, dwell)
    for (v, d), (_, wait) in zip(path, path):
        steps, w = leg(w, v, d, b, tau, wait)
        pieces.extend(steps)
    assert w == 0
    return pieces


def passage(steps, gate=6, limit=24):
    # Track first opportunities in either direction. All later starts are
    # translated by the same net displacement because velocities reset.
    x = length = low = high = Q(0)
    first = None
    for dx in steps:
        x += dx
        length += abs(dx)
        if first is None and abs(x) >= gate:
            first = sign(x), length - (abs(x) - gate)
        low = min(low, x)
        high = max(high, x)
    if first:
        cycle, used = first
    else:
        cycle, used = 0, Q(0)
        if x:
            room = gate - (high if x > 0 else -low)
            k = -(-room // abs(x))  # number of whole cycles before exit cycle
            if k < limit:
                y, used = k*x, k*length
                for dx in steps:
                    y += dx
                    used += abs(dx)
                    if abs(y) >= gate:
                        cycle = sign(y)*(k+1)
                        used -= abs(y) - gate
                        break
                assert cycle
        if not cycle:
            used = length*limit
    return x, low, high, length, cycle, used


def trials(order, rig, frictions=(Q(1, 4), Q(3, 4))):
    return tuple(passage(trace(order, rig, f)) for f in frictions)


def census(rig):
    yield ['holes', 'ranks'] + [side+'_'+key for side in 'sf'
        for key in ('net', 'min', 'max', 'slip', 'exit', 'used')]
    for holes in combinations(range(1, 11), 7):
        for perm in shortest(7):
            order = tuple(holes[i-1] for i in perm)
            slow, fast = trials(order, rig)
            yield ['-'.join(map(str, holes)), ''.join(map(str, perm)), *slow, *fast]


if __name__ == '__main__':
    for name, rig in RIGS.items():
        start = process_time()
        write(name+'.csv', census(rig))
        print(name, process_time()-start, flush=True)
