"""Synthetic work, receipt clocks and scoring interventions, not reader code."""

from collections import deque
from itertools import product

WORK = {
    "dev": ((1, 4, 7, 10, 13, 16, 19, 22), (4, 9, 14, 19)),
    "test": ((1, 4, 6, 9, 13, 15, 18, 22, 24), (3, 8, 12, 17)),
}
LOADS = (0, 3, 5, 6, 9, 10, 12, 15)
GATES = ("A", "B", "and", "or", "M", "twinA", "twinB")
OFFSETS = ((0, 0, 0, 0), (-1, 1, 0, -1), (1, -1, 0, -1))
PROFILES = ("now", "one", "three", "jitter", "holes", "noY")
TIMES = range(1, 25)


def busy(starts, word, t):
    return any(word & (1 << i) and t in (s, s+1) for i, s in enumerate(starts))


class Line:
    def __init__(self, kind, starts, word):
        self.kind = kind
        self.starts = starts
        self.word = word
        self.queue = deque()
        self.cooldown = 0

    def step(self, t, incoming):
        occupied = busy(self.starts, self.word, t)
        if self.kind == "queue":
            if incoming:
                self.queue.append(t)
            if not occupied and self.queue:
                self.queue.popleft()
                return 1
            return 0
        if self.kind == "cool":
            out = int(incoming and not self.cooldown)
            self.cooldown = 2 if occupied else max(0, self.cooldown-1)
            return out
        raise ValueError("invalid machine")


def output(gate, a, b, m, independent_a, independent_b):
    # The two auxiliary producers share ordinary load, not the measured exits.
    return {"A": a, "B": b, "and": a & b, "or": a | b, "M": m,
            "twinA": independent_a, "twinB": independent_b}[gate]


def old_table(kind):
    lane_a = Line(kind, (), 0)
    lane_b = Line(kind, (), 0)
    past = []
    for t, m in enumerate(map(int, "010110001101"), 1):
        a, b = lane_a.step(t, m), lane_b.step(t, m)
        assert a == b == m
        past.append([m, a])
    values = [{y for x, y in past if x == key} for key in (0, 1)]
    return past, [next(iter(v)) if len(v) == 1 else None for v in values]


def live(stage, kind):
    orders, starts = WORK[stage]
    # A pair, plus a separately updated pair that can be wired to the output.
    instances = {pair: [Line(kind, starts, w) for w in pair+pair]
                 for pair in product(LOADS, repeat=2)}
    for t in TIMES:
        m = int(t in orders)
        frames = {}
        for pair, lines in instances.items():
            a, b, copy_a, copy_b = (line.step(t, m) for line in lines)
            frames[pair] = (a, b, m, copy_a, copy_b)
        yield frames


def delay(profile, col, t):
    if profile == "noY" and col == 3 or profile == "holes" and t % 4 == 1:
        return None
    if profile in ("jitter", "holes"):
        return (t+(0, 0, 1, 2)[col]) % 4
    return {"now": 0, "one": 1, "three": 3, "noY": 0}[profile]


def interventions(gate, frames):
    """Scoring copy: toggle exactly one terminal exit on exactly one round."""
    effect_a = effect_b = 0
    for pos, (a, b, m, ca, cb) in enumerate(frames):
        recorded = output(gate, a, b, m, ca, cb)
        if output(gate, 1-a, b, m, ca, cb) != recorded:
            effect_a |= 1 << pos
        if output(gate, a, 1-b, m, ca, cb) != recorded:
            effect_b |= 1 << pos
    return effect_a, effect_b
