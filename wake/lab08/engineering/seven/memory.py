"""Learn a vote for each visited cell. An empty cell carries no vote."""

from functools import cache

from reader import WEIGHTS, ranks


COMPARISONS = tuple(w for w in WEIGHTS if next(a for a in w if a) > 0)
BLOCK = (1 << 25) - 1
FULL = (1 << 75) - 1


@cache
def signs(x):
    result = [0, 0, 0]
    for j, w in enumerate(COMPARISONS):
        z = sum(u * v for u, v in zip(x, w))
        result[1 + (z > 0) - (z < 0)] |= 1 << j
    return tuple(result)


@cache
def cell(left, right):
    # A plane is a possible pair of signs. One bit per comparison
    # and lag. The other two lag blocks are filled by the caller.
    return sum((a & b) << (75 * (3 * i + j))
               for i, a in enumerate(left) for j, b in enumerate(right))


def project(mask):
    """Return all comparisons for which at least one of nine cells is set."""
    for steps in (1, 2, 4, 8):
        mask |= mask >> (75 * steps)
    return mask & FULL


def support(fast, slow, query, allowed):
    live = allowed & ~project(fast & slow)
    yes = live & project(query & fast)
    no = live & project(query & slow)
    return live, yes, no


def verdict(live, yes, no, n, quick, incomplete=False):
    if not 0 < quick < n:
        return "one"
    if not live:
        return "none"
    if not incomplete and live != yes | no:
        return "open"
    if not yes and not no:
        return "open"
    if yes and no:
        return "split"
    return "free" if yes else "slow"


def collect(records):
    fast = slow = 0
    for key, label in records:
        if label:
            fast |= key
        else:
            slow |= key
    return fast, slow


def revision(records, query, allowed):
    """Remove every old vote once without modifying the observations."""
    n = len(records)
    quick = sum(y for _, y in records)
    a, b = collect(records)
    live, yes, no = support(a, b, query, allowed)
    reason = verdict(live, yes, no, n, quick)
    base = int(reason != "free")

    def vote(h, s, length=n, count=quick):
        return int(verdict(*support(h, s, query, allowed), length, count) != "free")

    prefixes = [(0, 0)]
    for key, y in records:
        x, z = prefixes[-1]
        prefixes.append((x | key, z) if y else (x, z | key))
    u = v = flips = 0
    for i in range(n - 1, -1, -1):
        key, y = records[i]
        f, s = prefixes[i]
        if vote(u | f, v | s, n - 1, quick - y) != base:
            flips |= 1 << i
        if y:
            u |= key
        else:
            v |= key
    swap = ""
    if 0 < quick < n:
        j = next(j for j, (_, y) in enumerate(records) if y != records[0][1])
        swap = vote(*collect((key, not y if i in (0, j) else y)
                             for i, (key, y) in enumerate(records)))
    shift = vote(*collect((key, records[i - 1][1]) for i, (key, _) in enumerate(records)))
    return (n, quick, live.bit_count(), yes.bit_count(), reason, base,
            vote(0, 0, 0, 0), format(flips, "x"), swap, shift)


def diagnostics(records, query):
    fast, slow = collect(records)
    n, quick = len(records), sum(y for _, y in records)
    live, yes, no = support(fast, slow, query, FULL)
    values = []
    for shift in (0, 25, 50):
        part = BLOCK << shift
        sizes = [(mask & part).bit_count() for mask in (live, yes, no, live & ~(yes | no))]
        reason = verdict(live & ~part, yes & ~part, no & ~part, n, quick)
        values.extend((*sizes, int(reason != "free")))
    return tuple(values)


class Tables:
    def __init__(self, mode):
        self.mode = mode
        self.allowed = BLOCK if mode in ("today", "prev") else FULL
        self.best = None
        self.habit = False
        self.always = False
        self.history = []
        self.records = []
        self.quick = self.hot = self.cold = 0
        self.query = 0
        self.reports = []

    def choose(self, meters):
        signs_now = signs(ranks(meters) if self.mode == "ranklink" else meters)
        old = self.history
        if self.mode == "today":
            self.query = cell(signs_now, signs_now)
        else:
            self.query = sum(cell(row, signs_now) << (25 * j)
                             for j, row in enumerate(reversed(old[-3:])))
        self.history.append(signs_now)
        if not self.habit:
            return 0
        live, yes, no = support(self.hot, self.cold, self.query, self.allowed)
        reason = verdict(live, yes, no, len(self.records), self.quick, self.mode == "covered")
        if self.mode == "permanent" and reason == "free":
            self.always = True
        return int(not self.always and reason != "free")

    def receive(self, meters, wait, duration):
        if wait:
            if len(self.history) < 4:
                raise ArithmeticError("missing past")
            quick = duration == self.best
            self.records.append((self.query, quick))
            self.quick += int(quick)
            if quick:
                self.hot |= self.query
            else:
                self.cold |= self.query
        elif self.best is not None and duration > self.best + 1:
            self.habit = True
        self.best = duration if self.best is None else min(self.best, duration)

    def inspect(self, meters):
        self.reports.append(diagnostics(self.records, self.query))
        return revision(self.records, self.query, self.allowed)
