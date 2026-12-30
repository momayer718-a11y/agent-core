"""A local reader. Inputs contain no route designation, clock or schedule."""

from functools import cache
from itertools import product


WEIGHTS = tuple(v for v in product((-1, 0, 1), repeat=4) if min(v) < 0 < max(v))
ALL = (1 << len(WEIGHTS)) - 1


@cache
def votes(x):
    return sum(1 << j for j, v in enumerate(WEIGHTS)
               if sum(a * b for a, b in zip(x, v)) > 0)


def ranks(x):
    return tuple(1 + sum(t < s for t in x) for s in x)


def judge(live, n, fast, mask):
    """Do not grant an exception when evidence is one-sided or ambiguous."""
    if not 0 < fast < n:
        return "one"
    if not live:
        return "none"
    yes = live & mask
    if yes == live:
        return "free"
    return "split" if yes else "slow"


def altered(records, mask, live, fast):
    """Re-read this decision only. All indexes refer to waited records."""
    n = len(records)
    prefix = [ALL]
    for v, y in records:
        prefix.append(prefix[-1] & (v if y else ALL ^ v))
    if live != prefix[-1]:
        raise ArithmeticError("prefix filter")
    base = judge(live, n, fast, mask) != "free"
    flips = 0
    suffix = ALL
    for i in range(n - 1, -1, -1):
        v, y = records[i]
        after = judge(prefix[i] & suffix, n - 1, fast - y, mask) != "free"
        if after != base:
            flips |= 1 << i
        suffix &= v if y else ALL ^ v

    def changed(values):
        remainder = ALL
        for (v, _), y in zip(records, values, strict=True):
            remainder &= v if y else ALL ^ v
        return int(judge(remainder, n, fast, mask) != "free")

    labels = [y for _, y in records]
    shifted = changed(labels[-1:] + labels[:-1])
    swap = ""
    if 0 < fast < n:
        j = labels.index(not labels[0])
        labels[0], labels[j] = labels[j], labels[0]
        swap = changed(labels)
    return (n, fast, live.bit_count(), (live & mask).bit_count(),
            judge(live, n, fast, mask), int(base),
            int(judge(ALL, 0, 0, mask) != "free"), format(flips, "x"), swap, shifted)


class Reader:
    def __init__(self, rule):
        self.rule = rule
        self.best = None
        self.habit = False
        self.changed = False
        self.live = ALL
        self.fast = 0
        self.records = []
        self.table = {}

    def signal(self, x):
        return votes(ranks(x) if self.rule == "rank" else x)

    def choose(self, x):
        if self.rule == "now" or not self.habit:
            return 0
        n = len(self.records)
        if self.rule == "keep":
            return 1
        if self.rule == "current":
            return int(x[0] + x[1] <= x[2] + x[3])
        if self.rule == "exact":
            return int(not (0 < self.fast < n and self.table.get(x) == {True}))
        if self.rule not in ("sum", "rank", "forever"):
            raise ValueError("unsupported rule")
        waive = judge(self.live, n, self.fast, self.signal(x)) == "free"
        self.changed |= waive
        return int(not (self.changed if self.rule == "forever" else waive))

    def receive(self, x, wait, duration):
        if not wait and self.best is not None and duration > self.best + 1:
            self.habit = True
        if wait:
            quick = duration == self.best
            v = self.signal(x)
            self.live &= v if quick else ALL ^ v
            self.fast += int(quick)
            self.records.append((v, quick))
            self.table.setdefault(x, set()).add(quick)
        self.best = duration if self.best is None else min(self.best, duration)

    def inspect(self, x):
        return altered(self.records, self.signal(x), self.live, self.fast)
