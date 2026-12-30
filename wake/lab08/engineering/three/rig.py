"""Two synthetic mechanisms. Only the scoring side can instantiate them."""

import csv
from io import StringIO
from itertools import product


QUERIES = "abc"
CHANNELS = "ABGHMST"
WIRING = {"wheel": ("MS", "AH", "TG", "B"), "pan": ("HB", "MT", "SG", "A")}
MODES = ("quiet", "physical", "meter", "arrival", "hidden")
START = (0, 1, 3, 2)


def csv_text(rows):
    out = StringIO()
    csv.writer(out, lineterminator="\n").writerows(rows)
    return out.getvalue()


def advance(world, pair):
    a, b = pair
    if world == "wheel":
        return ((a + 1) % 4, (b + 1) % 4)
    if a:
        return a - 1, b + 1
    return b, 0


def disturb(world, pair):
    a, b = pair
    if world == "wheel":
        return ((a + 1) % 4, b)
    return (a - 1, b) if a else (0, b - 1)


class Rig:
    """Separate material state and the positions recorded by the instrument."""

    def __init__(self, world, start=START, site=0, cut=0, mode="quiet"):
        if mode not in MODES or world not in WIRING:
            raise ValueError("bad world")
        self.world = world
        self.real = [(s, s if world == "wheel" else 3 - s) for s in start[:3]]
        self.meter = self.real.copy()
        self.clock = start[3]
        self.site = site
        self.cut = cut
        self.mode = mode
        self.armed = False
        self.tick = 0

    def snapshot(self):
        keys = "".join(WIRING[self.world])
        values = [v for pair in self.meter for v in pair] + [self.clock]
        reading = dict(zip(keys, values, strict=True))
        return "".join(str(reading[name]) for name in CHANNELS)

    def open(self, q):
        if self.armed and q == self.site:
            self.real[q] = disturb(self.world, self.real[q])
            self.meter[q] = disturb(self.world, self.meter[q])
            self.armed = False
        return self.snapshot()

    def release(self, q):
        a, b = self.real[q]
        if self.world == "wheel":
            value = ((0, 2, 3)[q] + a - b) % 4
        else:
            value = a + b + q
        self.real[q] = advance(self.world, self.real[q])
        self.meter[q] = advance(self.world, self.meter[q])
        self.clock = (self.clock + 1) % 4
        self.tick += 1
        if self.tick == self.cut:
            j = self.site
            if self.mode in ("physical", "hidden"):
                self.real[j] = disturb(self.world, self.real[j])
            if self.mode in ("physical", "meter"):
                self.meter[j] = disturb(self.world, self.meter[j])
            self.armed = self.mode == "arrival"
        return str(value), self.snapshot()


def archive():
    rows = [["world", "before", "query", "outcome", "after"]]
    for world in WIRING:
        for start in product(range(4), repeat=4):
            for q, request in enumerate(QUERIES):
                machine = Rig(world, start)
                rows.append([world, machine.open(q), request, *machine.release(q)])
    return csv_text(rows)
