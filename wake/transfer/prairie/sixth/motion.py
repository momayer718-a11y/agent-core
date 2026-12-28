"""Constant-acceleration events in laboratory velocities, rational arithmetic."""
from fractions import Fraction as Q
from functools import cache
from itertools import product
from typing import NamedTuple

ZERO = Q(0)
S, F = Q(1, 5), Q(3, 5)
H = Q(1, 4)
WAIT = Q(6)


class Path(NamedTuple):
    end: Q
    low: Q
    high: Q
    heat: Q

    def flip(self):
        return Path(-self.end, -self.high, -self.low, self.heat)

    def then(self, p):
        return Path(self.end + p.end, min(self.low, self.end + p.low),
                    max(self.high, self.end + p.high), self.heat + p.heat)


def sign(x):
    return (x > 0) - (x < 0)


@cache
def solve(A, signs, fs):
    # Guess the signs immediately after the event, including sustained rest.
    choices = [(s,) if s else (-1, 0, 1) for s in signs]
    out = set()
    for modes in product(*choices):
        slip = [-s*f for s, f in zip(modes, fs)]
        body = (A - sum(slip)) / (1 + modes.count(0))
        acc = tuple(a if s else body for s, a in zip(modes, slip))
        if any(abs(a) > f for a, f in zip(acc, fs)):
            continue
        if all(old or sign(a - body) == s
               for old, a, s in zip(signs, acc, modes)):
            out.add(acc)
    assert len(out) == 1
    return out.pop()


@cache
def stroke(d, fs, h=H, wait=WAIT, direction=1, trace=False):
    assert 0 < h <= d and wait >= 0 and direction in (-1, 1)
    u = [ZERO] * len(fs)
    paths = [Path(ZERO, ZERO, ZERO, ZERO)] * len(fs)
    v = work = clock = ZERO
    ramp = Q(direction) / h
    for left, A in ((h, ramp), (d-h, ZERO), (h, -ramp), (wait, ZERO)):
        guard = 0
        while left:
            guard += 1
            assert guard <= 30
            w = [x + sum(u) - v for x in u]
            a = solve(A, tuple(map(sign, w)), fs)
            dw = [y + sum(a) - A for y in a]
            step = min([left] + [-z/r for z, r in zip(w, dw) if z*r < 0])
            if trace:
                print(*(str(x) for x in (clock, step, v, *u, *w, *a)))
            for i, (z, r, f) in enumerate(zip(w, dw, fs)):
                dx = step * (z + step*r/2)
                paths[i] = paths[i].then(Path(dx, min(0, dx), max(0, dx), f*abs(dx)))
                u[i] += a[i] * step
            work += step * (v + step*A/2) * (A + sum(a))
            v += step * A
            left -= step
            clock += step
    assert v == 0 and not any(u)
    assert work == sum(p.heat for p in paths)
    return tuple(paths)


def join(parts):
    p = Path(ZERO, ZERO, ZERO, ZERO)
    for part in parts:
        p = p.then(part)
    return p


def run(word, fs, h=H, wait=WAIT):
    rows = [stroke(abs(d), fs, h, wait, sign(d)) for d in word]
    return tuple(map(join, zip(*rows)))
