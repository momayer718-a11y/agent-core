"""Two independent synthetic dynamics and counterfactual delivery checks."""

from itertools import product

ALPHABET = ((0, 0), (1, 0), (0, 1), (3, 0), (0, 3), (2, 2))
ENGINES = ("queue", "heat")
LABELS = ("east", "west")
GATES = ("left", "right", "first", "last", "outside")


def deliver(gate, left, right, outside):
    return (left, right, min(left, right), max(left, right), outside)[gate]


def effect(gate, left, right, outside, idle):
    # Replay the single job in separate branches while holding its past fixed.
    def right_time(a, b):
        return deliver(gate, a, b, outside) <= 5
    x = right_time(idle, right) != right_time(6, right)
    y = right_time(left, idle) != right_time(left, 6)
    joint = right_time(idle, idle) != right_time(6, 6)
    return int(x) + 2 * int(y), int(joint)


def change(engine, previous, amount, job):
    if engine == "queue":
        # The principal job joins before the ordinary auxiliary work.
        after_service = previous + (2, 4)[job] + amount
        return max(0, after_service - 4)
    if engine == "heat":
        return (previous + amount + int(job == 1)) // 2
    raise ValueError(engine)


class Plant:
    def __init__(self, engine, gate, start, word):
        self.engine = engine
        self.gate = gate
        self.start = start
        self.word = word
        self.z = [0, 0]

    def job(self, i):
        return (self.start + i) % 2

    def demand(self, i):
        return self.word[i % len(self.word)]

    def outside(self, i, q, idle, demand):
        return idle

    def sensor(self, i, demand):
        return demand

    def available(self, i, tick):
        return tick

    def advance(self, i):
        q, b = self.job(i), self.demand(i)
        idle = (2, 4)[q]
        a, c = self.z[0] + idle, self.z[1] + idle
        external = self.outside(i, q, idle, b)
        taken = deliver(self.gate, a, c, external)
        influence, joint = effect(self.gate, a, c, external, idle)
        for side in range(2):
            self.z[side] = change(self.engine, self.z[side], b[side], q)
        measured = self.sensor(i, b)
        return [q, *measured, a, c, taken, self.available(i, 4 * i + taken), influence, joint]


def calibrate(engine, labels):
    history = []
    for q in range(2):
        activity = Plant(engine, 0, q, [(0, 0)]).advance(0)
        history.append([q, *activity[3:6]])
    return [engine, labels, history]


def events(i, row, labels):
    start = 4 * i
    q, left, right, a, b, out, seen = row[:7]
    yield [i, "job", start, start, q]
    yield [i, "load", start + 1, start + 1, [left, right]]
    yield [i, labels[0], start + a, start + a, None]
    yield [i, labels[1], start + b, start + b, None]
    if seen >= 0:
        yield [i, "take", start + out, seen, None]


def development(engine):
    for word in product(ALPHABET, repeat=4):
        for start in (0, 1):
            for gate in range(len(GATES)):
                yield Plant(engine, gate, start, word)
