"""Exact sign certificates on a unit square, from power to Bernstein basis."""
from fractions import Fraction as Q
from functools import cache
from math import comb


class Poly:
    def __init__(self, terms):
        self.c = {k: v for k, v in terms.items() if v}

    @staticmethod
    def wrap(t):
        if isinstance(t, Poly):
            return t
        assert isinstance(t, (int, Q))
        return Poly({(0, 0): Q(t)})

    def __add__(self, other):
        out = self.c.copy()
        for k, v in Poly.wrap(other).c.items():
            out[k] = out.get(k, 0) + v
        return Poly(out)

    __radd__ = __add__

    def __neg__(self):
        return Poly({k: -v for k, v in self.c.items()})

    def __sub__(self, other):
        return self + (-other)

    def __rsub__(self, other):
        return -self + other

    def __mul__(self, other):
        out = {}
        for (a, b), v in self.c.items():
            for (i, j), z in Poly.wrap(other).c.items():
                key = a+i, b+j
                out[key] = out.get(key, 0) + v*z
        return Poly(out)

    __rmul__ = __mul__

    def __truediv__(self, n):
        return self * Q(1, n)

    def __pow__(self, n):
        assert isinstance(n, int) and n >= 0
        out = Poly.wrap(1)
        for _ in range(n):
            out = out*self
        return out


X = Poly({(1, 0): Q(1)})
Y = Poly({(0, 1): Q(1)})


@cache
def weight(i, j, n):
    return Q(comb(i, j), comb(n, j))


def net(p):
    terms = Poly.wrap(p).c
    n = max(i for i, j in terms)
    m = max(j for i, j in terms)
    return [[sum(c*weight(i, a, n)*weight(j, b, m) for (a, b), c in terms.items()
                 if a <= i and b <= j)
             for j in range(m+1)] for i in range(n+1)]


def split_row(row):
    l, r = [], []
    while row:
        l.append(row[0])
        r.append(row[-1])
        row = [(x+y)/2 for x, y in zip(row, row[1:])]
    return l, r[::-1]


def halves(grid, axis):
    if not axis:
        grid = list(zip(*grid))
    for side in zip(*(split_row(row) for row in grid)):
        yield side if axis else list(zip(*side))


def certify(p):
    rows = net(p)
    todo = [(rows, 0)]
    depth = count = 0
    smallest = None
    while todo:
        grid, level = todo.pop()
        low = min(map(min, grid))
        if low > 0:
            depth = max(depth, level)
            count += 1
            smallest = low if smallest is None else min(smallest, low)
        else:
            assert level < 40 and count < 10000, (level, count, low)
            todo.extend((z, level+1) for z in halves(grid, level % 2))
    return len(rows)-1, len(rows[0])-1, count, depth, smallest
