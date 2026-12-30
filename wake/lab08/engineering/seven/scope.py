"""Look farther back only when every shorter account has broken down."""

from memory import BLOCK, cell, signs, support


ADAPT = ("quiet", "once", "echo", "older", "brake")
LOCAL = (*ADAPT, "wide", "link")


def query(past, now):
    return tuple(cell(signs(x), signs(now)) for x in reversed(past))


class Map:
    def __init__(self):
        self.good = []
        self.bad = []

    def add(self, q, fast):
        if not self.good:
            self.good = [0] * len(q)
            self.bad = [0] * len(q)
        values = self.good if fast else self.bad
        for j, k in enumerate(q):
            if j >= len(values):
                break
            values[j] |= k

    def choose(self, q, fixed=0):
        if not self.good:
            return 0, 1
        enough = bool(self.good[0]) and bool(self.bad[0])
        used = free = 0
        for j in range(fixed or len(self.good)):
            live, yes, _ = support(self.good[j], self.bad[j], q[j], BLOCK)
            if not live:
                continue
            if not fixed:
                return j + 1, int(not enough or yes != live)
            used |= 1 << j
            if yes == live:
                free |= 1 << j
        if not fixed:
            return 0, 1
        return used, int(not enough or not used or free != used)

    def frozen(self):
        return tuple(self.good), tuple(self.bad)


class Search:
    def __init__(self, policy):
        if policy not in LOCAL:
            raise ValueError("mode")
        self.policy = policy
        self.best = None
        self.habit = False
        self.history = ()
        self.old = ()
        self.spent = False
        self.store = Map()
        self.levels = []
        self.states = []

    def state(self):
        prior = self.old if self.policy == "older" else ()
        return self.best, self.habit, self.history, prior, self.spent, self.store.frozen()

    def choose(self, meters):
        self.states.append(self.state())
        self.key = query(self.history, meters)
        self.history = (*self.history, meters)[-4:]
        depth, action = 0, 0
        if self.habit:
            if self.policy == "brake" and self.spent:
                action = 1
            else:
                limit = {"wide": 4, "link": 3}.get(self.policy, 0)
                depth, action = self.store.choose(self.key, limit)
        self.levels.append(depth)
        return action

    def receive(self, meters, wait, duration):
        blocked = not wait and self.best is not None and duration > self.best + 1
        if wait:
            self.store.add(self.key, duration == self.best)
        elif self.habit and blocked:
            if self.policy == "echo":
                self.store.add(self.key, False)
            if self.policy in ("older", "once", "brake") and not self.spent:
                self.spent = True
                if self.policy != "brake":
                    self.store.add(self.old if self.policy == "older" else self.key, False)
        if blocked:
            self.habit = True
        self.best = duration if self.best is None else min(self.best, duration)
        self.old = self.key


def reread(items, path):
    """Hold every actual action fixed, omit evidence only within the reader."""
    past = ()
    full, minus, quiet = Map(), Map(), Map()
    fired = False
    answer = []
    best = None
    active = False
    for j, (a, entry) in enumerate(zip(items, path, strict=True)):
        x = a.meters
        q = query(past, x)
        if j >= len(items) - 5:
            row = tuple(v for book in (full, minus, quiet) for v in book.choose(q))
            if row[1] != entry[0]:
                raise ArithmeticError("inconsistent replay")
            answer.append(row)
        past = (*past, x)[-4:]
        wait = entry[0]
        duration = 2 + entry[2]
        if wait:
            for book in (full, minus, quiet):
                book.add(q, duration == best)
        if not wait and best is not None and duration > best + 1:
            if active:
                full.add(q, False)
                if fired:
                    minus.add(q, False)
                fired = True
            active = True
        best = min(best, duration) if best is not None else duration
    return answer
