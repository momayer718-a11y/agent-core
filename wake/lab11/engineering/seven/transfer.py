"""Recipient logic. No machine, external world, calendar, job labels or rewards."""

from collections import namedtuple
from itertools import permutations

Step = namedtuple("Step", "hold status live references")
CORRESPONDENCE = tuple(permutations(range(3)))
FIXED = (0, 1, 2)
METHODS = ("rank", "mask", "swap", "reverse", "bag", "erase", "position", "raw",
           "current", "keep", "go")


def edit(packet, method):
    if method == "erase":
        return ()
    if method == "reverse":
        return tuple(reversed(packet))
    rows = list(packet)
    if method == "mask":
        rows[1] = (*rows[1][:2], None)
    if method == "swap":
        a, b = rows[1][2], rows[2][2]
        rows[1], rows[2] = (*rows[1][:2], b), (*rows[2][:2], a)
    return tuple(rows)


def observed(tick, prepared, raw=False):
    intervals = tuple(tick-t for t in prepared)
    if raw:
        return intervals
    return tuple(1+sum(t < x for t in intervals) for x in intervals)


def reorder(row, order):
    return tuple(row[k] for k in order)


def verdict(refs, receipts):
    if not refs or any(not group for group in refs):
        return "unseen"
    values = [receipts[i] for group in refs for i in group]
    observed_times = [x for x in receipts if x is not None]
    if None in values or len(set(observed_times)) < 2:
        return "missing"
    short = min(observed_times)
    if all(x == short for x in values):
        return "fast"
    if short not in values:
        return "slow"
    return "divided"


class Receiver:
    """Accept one job at a time. Only the adjacent pair restricts the remaining maps."""

    def __init__(self, packet, habit, method="rank"):
        if method not in METHODS:
            raise ValueError("unknown method")
        self.habit = habit
        self.method = method
        memory = edit(packet, method)
        names = [observed(t, p, method == "raw") for t, p, _ in memory]
        self.edges = set(zip(names, names[1:]))
        self.receipts = tuple(x[-1] for x in memory)
        self.rows = {w: tuple(j for j, y in enumerate(names) if y == w) for w in names}
        self.live = (FIXED,) if method in ("position", "raw") else CORRESPONDENCE
        self.last = None

    def receive(self, tick, prepared):
        word = observed(tick, prepared, self.method == "raw")
        if self.method in ("keep", "go", "current"):
            free = self.method == "go" or (self.method == "current" and word[0] == 1)
            return Step(0 if free else self.habit, "given", (), ())
        if self.method in ("rank", "mask", "swap", "reverse") and self.last is not None:
            self.live = tuple(m for m in self.live
                              if (reorder(self.last, m), reorder(word, m)) in self.edges)
        self.last = word
        refs = tuple(self.rows.get(reorder(word, m), ()) for m in self.live)
        status = verdict(refs, self.receipts) if self.live else "no_map"
        return Step(0 if status == "fast" else self.habit, status, self.live, refs)


def receive_all(packet, habit, method, frames):
    worker = Receiver(packet, habit, method)
    return tuple(worker.receive(t, p) for t, p in frames)
