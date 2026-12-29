"""A board is static wiring plus identical double-sided flipping mirrors."""
from collections import namedtuple
from itertools import product

W, N, E, S = range(4)
STEP = ((0, -1), (-1, 0), (0, 1), (1, 0))
Trip = namedtuple("Trip", "time hole touches cut end exit length")
Hit = namedtuple("Hit", "cell inlet outlet state east drain")
# Sentinel drain values are outside the nonnegative west row numbers.
LIVE, LOST, KEPT = -1, -2, -3


def designs():
    for h, w in product(range(2, 5), repeat=2):
        for r in range(h):
            yield h, w, r


class Board:
    def __init__(self, h, w, r, drains=None, east=None):
        self.h, self.w, self.r = h, w, r
        self.size = 1 << (h*w)
        self.limit = 4*h*w*self.size + 1
        self.bits = tuple(1 << i for i in reversed(range(h*w)))
        if drains is None:
            drains = (r,)
        assert r in drains
        if east is None:
            east = tuple(range(h))
        assert east in (LOST, KEPT) or sorted(east) == list(range(h))
        self.wire = []
        for i in range(h*w):
            y, x = divmod(i, w)
            ports = []
            for out, (dy, dx) in enumerate(STEP):
                b, a = y + dy, x + dx
                hole, drain = -1, LIVE
                if 0 <= a < w and 0 <= b < h:
                    cell, side = b*w + a, out ^ 2
                else:
                    cell, side = i, out
                    if a < 0 and y in drains:
                        drain = y
                    elif a == w:
                        if east != LOST:
                            hole = y
                        if east in (LOST, KEPT):
                            drain = east
                        else:
                            cell = east[y]*w + w - 1
                ports.append((cell, side, hole, drain))
            self.wire.append(ports)

    def flight(self, state, *, start=None, log=None):
        i, p = (self.r*self.w, W) if start is None else start
        t = touches = 0
        first = hole = cut = -1
        while t < self.limit:
            t += 1
            bit = self.bits[i]
            q = p ^ (3 if state & bit else 1)
            state ^= bit
            dest, side, east, drain = self.wire[i][q]
            if log is not None:
                log.append(Hit(i, p, q, state, east, drain))
            if east >= 0:
                if not touches:
                    first, hole, cut = t, east, state
                touches += 1
            if drain != LIVE:
                return Trip(first, hole, touches, cut, state, drain, t)
            i, p = dest, side
        raise ArithmeticError("internal path exceeded bound")

    def table(self):
        return [self.flight(x) for x in range(self.size)]


def grade(base, later):
    if later.time < 0:
        return "miss"
    if later.hole != base.hole:
        return "other"
    if later.time < base.time:
        return "fast"
    return "tie" if later.time == base.time else "slow"


def streak(table, base):
    """Number of consecutive faster same-hole deliveries after this trip."""
    y = base.end
    past = set()
    while y not in past:
        leg = table[y]
        if grade(base, leg) != "fast":
            return len(past)
        past.add(y)
        y = leg.end
    return -1
