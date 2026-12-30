"""Synthetic machines. Keep this module outside the predictor and the CLI."""

from hashlib import sha256
from random import Random

FAMILIES = ("store", "press")
CONDITIONS = ("steady", "wear", "brief", "shock", "rewire")
SIZE = 80
STATIONS = 4


def rng(seed, stream):
    return Random(int.from_bytes(sha256(f"{seed}/{stream}".encode()).digest(), "big"))


def names(seed, renamed=False):
    queries = [f"q{x}" for x in range(4)]
    channels = [f"r{x}" for x in range(10)]
    rng(seed, "names").shuffle(queries)
    rng(seed, "wires").shuffle(channels)
    if renamed:
        queries = [f"k{19 - int(q[1:])}" for q in queries]
        channels = [f"s{21 - 2 * int(x[1:])}" for x in channels]
    return queries, channels


class Machine:
    def __init__(self, family, seed, phase="field", renamed=False):
        assert family in FAMILIES
        self.family = family
        self.q, self.x = names(seed, renamed)
        self.load = rng(seed, phase + ".load")
        self.schedule = rng(seed, phase + ".schedule")
        self.target = rng(seed, "unit").randrange(4)
        self.onset = rng(seed, "onset").randint(8, 15)
        self.n = [0] * 4
        self.stock = [20] * 4
        self.last = [0] * 4
        self.slip = [0] * 4
        self.touched = 0
        self.t = 0
        self.pair = [[-11, -11] for _ in range(4)]

    def panel(self):
        raw = (
            self.stock.copy()
            if self.family == "store"
            else [v for pair in self.pair for v in pair]
        )
        raw.extend([7, self.t % 2])
        return dict(zip(self.x, raw))

    def draw(self, order, condition):
        """One local use. Other sites retain their last readings."""
        assert condition in CONDITIONS
        self.t += 1
        changed = self.t >= self.onset
        site = (order + int(changed and condition == "rewire")) % 4
        relevant = changed and site == self.target
        if relevant:
            self.touched += 1
        weak = relevant and (
            condition in ("wear", "rewire")
            or (condition == "brief" and self.touched <= 2)
        )
        abrupt = relevant and condition == "shock"
        restored = relevant and condition == "brief" and self.touched > 2
        loss = self.load.randint(1, 3)
        high = self.n[site] % 2 == 0
        self.n[site] += 1
        if self.family == "store":
            demand = self.load.randint(10, 12) if high else self.load.randint(2, 6)
            # Refill what actually left on the previous visit, subject to capacity.
            refill = self.last[site]
            if weak:
                refill = max(0, refill - loss)
            if restored:
                refill += 2
            if abrupt:
                # The feed and the bin disconnect together at this visit.
                available = 0
            else:
                available = min(20, self.stock[site] + refill)
            shipped = min(available, demand)
            self.last[site] = shipped
            self.stock[site] = available - shipped
            ok = shipped == demand
        else:
            aim = (1 if high else -1) * self.load.randint(6, 16)
            if weak:
                self.slip[site] += min(loss, 2)
            if restored:
                self.slip[site] = max(0, self.slip[site] - 2)
            if abrupt:
                self.slip[site] = 12
            left = aim + self.load.randint(-1, 1)
            right = aim + self.load.randint(-1, 1) + self.slip[site]
            self.pair[site] = [left, right]
            ok = all(abs(x - aim) <= 7 for x in (left, right))
        return self.q[order], ("ready" if ok else "late"), self.panel()

    def field(self, condition):
        for _ in range(SIZE):
            yield self.draw(self.schedule.randrange(STATIONS), condition)


def reference(family, seed, renamed=False):
    m = Machine(family, seed, "reference", renamed)
    frames = [{"tick": 0, "query": None, "values": m.panel()}]
    for _ in range(48):
        block = list(range(STATIONS))
        m.schedule.shuffle(block)
        for a in block:
            q, out, panel = m.draw(a, "steady")
            assert out == "ready"
            frames.append({"tick": m.t, "query": q, "values": panel})
    return {"samples": frames}


def episodes(family, seed, renamed=False):
    out = []
    for r in ("earlyA", "earlyB"):
        m = Machine(family, seed, r, renamed)
        block = list(range(STATIONS))
        m.schedule.shuffle(block)
        out.append({"run": r, "steps": [list(m.draw(a, "steady")[:2]) for a in block]})
    return out
