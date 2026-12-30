"""Pure prefix learner. No access to the plant, case labels or scores."""

from typing import NamedTuple


POLICIES = ("exact", "quick", "positive", "last", "many")


class Tick(NamedTuple):
    amount: int

    def key(self):
        return "t" + str(self.amount)

    def expected(self, y, clock, e):
        if e >= self.amount:
            return y[e - self.amount]
        return None

    def active(self, y, clock):
        return sum(y[-self.amount:])

    def rank(self, old_length, old_turns):
        return self.amount * old_turns


def ticks(length, turns):
    return [Tick(i) for i in range(1, length // 4 + 1)]


class State(NamedTuple):
    y: tuple
    clock: tuple
    exact: tuple
    positive: tuple
    last: tuple
    count: tuple
    end: int


class Note(NamedTuple):
    reply: int
    a: int
    b: int
    pa: int
    pb: int
    full: int
    calls: str

    def pack(self):
        return ".".join(map(str, self))

    @classmethod
    def unpack(cls, code):
        fields = code.split(".")
        return cls(*map(int, fields[:-1]), fields[-1])


def name(scores):
    if scores[0] == scores[1]:
        return "-"
    return "a" if scores[0] > scores[1] else "b"


def narrow(laws, exact, positive, y, clock, e, values):
    keep, pos = list(exact), list(positive)
    for i, rule in enumerate(laws):
        prediction = rule.expected(y, clock, e)
        if prediction is None:
            continue
        for m, actual in enumerate(values):
            if prediction != actual:
                keep[m] &= ~(1 << i)
                if actual:
                    pos[m] &= ~(1 << i)
    return tuple(keep), tuple(pos)


class School:
    def __init__(self, archive, capacity, family=ticks):
        self.capacity = capacity
        old = {y for q, y, *_ in archive if q}
        if len(old) != 1:
            raise ValueError("old advice is not constant on requests")
        self.reply = old.pop()
        length = len(archive)
        y = tuple(row[1] for row in archive)
        clock = []
        turns = 0
        for row in archive:
            turns += row[2]
            clock.append(turns)
        roster = family(length, turns)
        exact = positive = ((1 << len(roster)) - 1,) * 2
        last = [-1, -1]
        count = [0, 0]
        for t, row in enumerate(archive):
            exact, positive = narrow(roster, exact, positive, y, clock, t, row[3:])
            for m, v in enumerate(row[3:]):
                if v:
                    last[m] = t
                    count[m] += v
        bits = exact[0] | exact[1] | positive[0] | positive[1]
        indices = [i for i in range(len(roster)) if bits >> i & 1]
        self.laws = [roster[i] for i in indices]
        self.ranks = [rule.rank(length, turns) for rule in self.laws]

        def compact(masks):
            return tuple(sum(((mask >> j) & 1) << i for i, j in enumerate(indices))
                         for mask in masks)

        self.initial = State(y, tuple(clock), compact(exact), compact(positive),
                             tuple(last), tuple(count), length - 1)

    def add(self, state, frame):
        # A frame contains current external output and motor stroke, then
        # optionally the occurrence time and two counts of one delivered pair.
        output, turn, *pair = frame
        y = state.y + (output,)
        clock = state.clock + (state.clock[-1] + turn,)
        if not pair:
            return state._replace(y=y, clock=clock)
        e, a, b = pair
        if not state.end < e < len(y):
            raise ValueError("noncausal or out-of-order pair")
        exact, positive = narrow(self.laws, state.exact, state.positive,
                                 y, clock, e, (a, b))
        last = tuple(e if v else t for t, v in zip(state.last, (a, b)))
        count = tuple(x + v for x, v in zip(state.count, (a, b)))
        return State(y, clock, exact, positive, last, count, e)

    def note(self, s):
        full = sum(1 << i for i, rule in enumerate(self.laws)
                   if rule.active(s.y, s.clock) >= self.capacity)

        def answer(masks):
            k = name(tuple(bool(mask) for mask in masks))
            if k == "-":
                return k
            mask = masks["ab".index(k)]
            return k if mask & ~full else k.upper()

        union = s.exact[0] | s.exact[1]
        ranks = [r for i, r in enumerate(self.ranks) if union >> i & 1]
        shortest = 0
        if ranks:
            low = min(ranks)
            shortest = sum(1 << i for i, r in enumerate(self.ranks) if r == low)
        choices = (answer(s.exact),
                   answer(tuple(v & shortest for v in s.exact)),
                   answer(s.positive), name(s.last), name(s.count))
        return Note(self.reply, *s.exact, *s.positive, full, "".join(choices))

    def manifest(self):
        return {"rules": [r.key() for r in self.laws], "ranks": self.ranks,
                "initial": self.note(self.initial).pack()}
