"""Steer finite paths using only legal single-site ticks. Never a sampling clock."""
from itertools import product
from seam import at, mask, head, first, spins, pack
from tables import table, save_new


class Cutoff(Exception):
    pass


class Ring:
    def __init__(self, x, cells, trace=None):
        self.x, self.cells, self.n = x, cells, len(cells)
        self.h, self.m = mask(cells, 0), mask(cells, 1)
        self.ticks = self.preps = self.steps = self.reversals = 0
        self.limit, self.trace = 50*self.n**2, trace
        self.stage = "initial"
        if trace is not None:
            self.log(-1, "initial")

    def log(self, j, event):
        state = ["".join(str(c[k]) for c in self.cells) for k in range(4)]
        shares = ".".join(str(c[4]) for c in self.cells)
        self.trace.append((self.ticks, self.stage, j, event, self.h, self.m, *state, shares))

    def tick(self, j):
        if self.ticks >= self.limit:
            raise Cutoff()
        rows, n = self.cells, self.n
        old = rows[j]
        now, event = at(rows[j-1], old, rows[(j+1) % n], self.x[j])
        self.ticks += 1
        if now[0] != old[0]:
            adjacent = (1 << j) | (1 << ((j-1) % n))
            self.h ^= adjacent
            if now[1] != old[1]:
                self.m ^= adjacent
            if event != "pair":
                self.steps += 1
        elif event == "prepare":
            self.preps += 1
        rows[j] = now
        if self.trace is not None:
            self.log(j, event)
        return event

    def select(self, edge, code):
        d, _, _, z = head(self.cells, edge)
        for _ in range((code-z) % 3):
            event = self.tick((edge+1-d) % self.n)
            assert event == "prepare"
        return (edge+d) % self.n

    def checked(self):
        assert mask(self.cells, 0) == self.h and mask(self.cells, 1) == self.m
        assert self.h.bit_count() % 2 == 1 and self.m.bit_count() % 2 == 1

    def merge_h(self):
        self.stage = "H"
        n = self.n
        while self.h.bit_count() > 1:
            adjacent = self.h & ((self.h << 1) | (self.h >> (n-1)))
            if adjacent:
                event = self.tick(first(adjacent))
                assert event == "pair"
                continue
            e = first(self.h)
            d = head(self.cells, e)[0]
            while True:
                j = (e+d) % n
                if (self.h >> ((e+2*d-1) % n)) & 1:
                    event = self.tick(j)
                    assert event == "pair"
                    break
                z = head(self.cells, e)[3]
                self.select(e, z or 1)
                event = self.tick(j)
                assert event not in ("judge", "pair", "idle", "prepare", "chase")
                e = (e+2*d-1) % n
        self.checked()
        assert self.h.bit_count() == 1

    def merge_m(self):
        self.stage = "M"
        n = self.n
        assert self.h.bit_count() == 1
        while self.m.bit_count() > 1:
            before = self.m.bit_count()
            while not self.h & self.m:
                e = first(self.h)
                event = self.tick((e+head(self.cells, e)[0]) % n)
                assert event == "pass"
            e = first(self.h)
            d = head(self.cells, e)[0]
            u = (e+2*d-1) % n
            while not (self.m >> u) & 1:
                u = (u+2*d-1) % n
            target = self.cells[(u+d) % n][2]
            j = self.select(e, 2-target)
            self.tick(j)
            while self.m.bit_count() == before:
                touch = self.h & self.m
                event = self.tick((first(self.h)+d) % n)
                assert event == ("chase" if touch else "pass")
            assert self.m.bit_count() == before-2
        self.checked()
        assert self.m.bit_count() == 1

    def decide(self):
        self.stage = "lap"
        n = self.n
        assert self.h.bit_count() == self.m.bit_count() == 1
        positive = sum(self.x)
        winner = int(positive*2 > n)
        length = (2 + min(positive, n-positive))*n
        start = None
        done = 0
        while done < 2:
            edge = first(self.h)
            d, c, p, z = head(self.cells, edge)
            if done:
                assert d == winner
            j = (edge+d) % n
            if self.h == self.m:
                self.select(edge, 0 if c == self.cells[j][2] else 1)
            event = self.tick(j)
            assert self.h == 1 << ((edge+2*d-1) % n)
            if event in ("heal", "clear"):
                start = self.steps
            if event == "judge":
                direction, carry, mode, selector = head(self.cells, first(self.h))
                self.reversals += (direction != d)
                assert self.m == self.h and (mode, selector) == (0, 0)
                assert carry == self.cells[(first(self.h)+direction) % n][2]
                if start is not None:
                    assert direction == winner and self.steps - start == length
                    done += 1
                    start = None
        self.checked()


def inputs_h(n):
    z = (0,)*n
    for s, a in product(product(range(2), repeat=n), repeat=2):
        yield Ring(z, [(v, 0, 0, 0, 30*w) for v, w in zip(s, a)])


def inputs_m(n):
    s = spins(n)
    x = tuple(i % 2 for i in range(n))
    for t, b in product(product(range(2), repeat=n), repeat=2):
        base = [(u, v, w, 1-w, 0) for u, v, w in zip(s, t, b)]
        for h in range(0, 60, 3):
            cells = base.copy()
            cells[0] = (*cells[0][:4], h)
            yield Ring(x, cells)


def inputs_lap(n):
    s = spins(n)
    for x in product(range(2), repeat=n):
        for live in range(2):
            base = [(v, v, 0, live, 0) for v in s]
            for h in range(0, 60, 3):
                cells = base.copy()
                cells[0] = (*cells[0][:4], h)
                yield Ring(x, cells)


def run(name, n, cases, method, factor):
    size = cutoff = checks = total = maximum = preps = steps = turns = 0
    limit = factor*n*n
    for ring in cases(n):
        size += 1
        ring.limit = limit
        try:
            method(ring)
        except Cutoff:
            cutoff += 1
        else:
            checks += 1
        total += ring.ticks
        maximum = max(maximum, ring.ticks)
        preps += ring.preps
        steps += ring.steps
        turns += ring.reversals
    return (name, n, size, limit, checks, cutoff, total, maximum, preps, steps, turns)


def example():
    trace = []
    ring = Ring(tuple(map(int, "0010111")), [(0,)*5]*7, trace)
    ring.merge_h()
    ring.merge_m()
    ring.decide()
    return trace


def outputs():
    rows = []
    for name, ns, cases, method, limit in (
        ("H", range(3, 10, 2), inputs_h, Ring.merge_h, 4),
        ("M", range(3, 8, 2), inputs_m, Ring.merge_m, 9),
        ("lap", range(3, 12, 2), inputs_lap, Ring.decide, 16),
    ):
        for n in ns:
            rows.append(run(name, n, cases, method, limit))
    return {
        "paths.csv": table("stage n cases cap complete cut ticks max_ticks prepares moves turns", rows),
        "path_example.csv": table("tick stage site event H M s t b l registers", example()),
    }


if __name__ == "__main__":
    save_new(outputs())
