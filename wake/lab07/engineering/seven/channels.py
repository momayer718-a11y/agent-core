"""Symmetric product channels and controls. No layout or tape information."""

from collections import Counter
from functools import lru_cache
from itertools import combinations
from math import prod

from spring import Spring


@lru_cache(maxsize=256)
def products(pins, depths):
    return tuple(prod(group) for degree in depths for group in combinations(pins, degree))


class Coupled(Spring):
    def __init__(self, width, wait, ordinary):
        super().__init__(width, wait, ordinary)
        self.depths = self.degrees(width)
        self.strain = [0]*len(products((1,)*width, self.depths))

    def degrees(self, width):
        return (1, 2)

    def impress(self, pins, impulse):
        for j, x in enumerate(products(pins, self.depths)):
            self.strain[j] += x * impulse

    def total(self, pins):
        return sum(h*x for h, x in zip(self.strain, products(pins, self.depths), strict=True))

    def cancel(self, pins):
        return self.total(pins) > 0


class Complete(Coupled):
    def degrees(self, width):
        return tuple(range(width+1))


class Repeat(Spring):
    def __init__(self, width, wait, ordinary):
        super().__init__(width, wait, ordinary)
        self.seen = Counter()

    def impress(self, pins, impulse):
        self.seen[pins] += impulse

    def cancel(self, pins):
        return self.seen[pins] > 0


class Current(Spring):
    def cancel(self, pins):
        return pins[0] > 0


class Permanent(Spring):
    def __init__(self, width, wait, ordinary):
        super().__init__(width, wait, ordinary)
        self.trigger = False

    def impress(self, pins, impulse):
        self.trigger |= impulse > 0

    def cancel(self, pins):
        return self.trigger
