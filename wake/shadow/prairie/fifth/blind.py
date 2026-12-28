"""All schedules at once, represented by bit planes. Produces blind.json."""
from collections import Counter
from itertools import permutations
import json

from cycles import measure, rings


def population(n, period):
    if period == 2:
        yield from rings(n)
        return
    for a in range(1, n-1):
        for b in range(2, n):
            if b == a or b == a + 1:
                continue
            free = sorted(set(range(n)) - {0, a, a + 1, b})
            indices = sorted(set(range(n)) - {0, a, b - 1, n - 1})
            wire = [0] * n
            wire[0], wire[b-1], wire[-1] = a, a+1, b
            for assignment in permutations(free):
                for i, x in zip(indices, assignment, strict=True):
                    wire[i] = x
                yield a, tuple(wire[a:] + wire[:a])


class Screen:
    def __init__(self, n, h):
        self.n = n
        self.h = h
        self.ones = (1 << (1 << h)) - 1
        self.planes = []
        for j in range(h):
            mask = sum(1 << w for w in range(1 << h) if w & (1 << j))
            self.planes.append((self.ones ^ mask, mask))
        self.remaining = [self.ones] * 3
        self.losses = []
        self.outside = 0
        self.missed = [0, 0]
        self.example = [None, None]

    def update(self, idx, u, d, x, y):
        h = self.h
        if d > h:
            self.outside += 1
            return
        for bit, (first, second) in enumerate(((x, y), (y, x))):
            if not 0 < first <= h and not 0 < second < h:
                self.missed[bit] += 1
                if self.example[bit] is None:
                    self.example[bit] = idx
        if not any(self.remaining):
            return
        q = [0] * self.n
        for i, j in zip(u, u[1:]):
            q[i] = j
        # reach[i]: starting at i can hit 0 during the suffix.
        reach = [0] * self.n
        any_start = 0
        for j, (left, right) in enumerate(self.planes):
            reach[0] = self.ones
            reach = [(z & left) | (reach[k] & right)
                     for z, k in zip(reach[1:] + [self.ones], q)]
            any_start |= reach[0]
            if j == h - 2:
                second_hit = reach[0]
        fits = [reach[0], reach[0] | second_hit, any_start]
        removed = [r & ~ok for r, ok in zip(self.remaining, fits)]
        if any(removed):
            self.losses.append([idx] + [format(bits, "x") for bits in removed])
            self.remaining = [r & ok for r, ok in zip(self.remaining, fits)]

    def data(self):
        winners = [[format(i, f"0{self.h}b") for i in range(1 << self.h)
                    if (bits >> i) & 1] for bits in self.remaining]
        return dict(h=self.h, outside=self.outside, alt_miss_inside=self.missed,
                    first_miss_inside=self.example, covers_inside=winners,
                    covers_all=winners if not self.outside else [[], [], []],
                    lost=self.losses)


def run(n, period):
    windows = [Screen(n, n-1)]
    if n % 2 == 0:
        windows.append(Screen(n, n-2))
    hist = Counter()
    for idx, (a, u) in enumerate(population(n, period)):
        _, d, x, y = measure(u)
        hist[d, x, y] += 1
        for w in windows:
            w.update(idx, u, d, x, y)
    return dict(n=n, period=period, size=hist.total(),
                counts=[[*k, v] for k, v in sorted(hist.items())],
                windows=[w.data() for w in windows])


if __name__ == "__main__":
    results = [run(n, b) for b in (2, 3) for n in range(b+1, 12)]
    print(json.dumps(results, separators=(",", ":")))
