"""Prefix observer. Input consists only of calibration and arrived events."""

import json
import sys

METHODS = ("single", "recent", "busy")


def predictions(a, b, idle):
    """Codes 0..3 are influence masks. Bit 2 marks a projected missed deadline."""
    x, y = a <= 5, b <= 5
    first = (0 if y else 1) | (0 if x else 2)
    last = (1 if y else 0) | (2 if x else 0)
    return (1 + 4 * (not x), 2 + 4 * (not y),
            first + 4 * (not (x or y)), last + 4 * (not (x and y)), 4 * (idle > 5))


def pick(pair):
    if pair[0] == pair[1]:
        return -1
    return int(pair[1] > pair[0])


class Observer:
    methods = METHODS

    def __init__(self, calibration):
        self.engine, self.labels, history = calibration
        self.idle = [None, None]
        self.old = []
        for key in range(2):
            answers = {int(out <= 5) for q, _, _, out in history if q == key}
            self.old.append(next(iter(answers)) if len(answers) == 1 else None)
            lags = {v for q, a, b, _ in history if q == key for v in (a, b)}
            if len(lags) != 1:
                raise ValueError("calibration does not identify idle times")
            self.idle[key] = next(iter(lags))
        self.allowed = 31
        self.z = [0, 0]
        self.jobs = {}
        self.loads = {}
        self.triples = {}
        self.latest = [-1, -1]
        self.busy = [0, 0]
        self.advanced = 0

    def narrow(self, i, triple):
        a, b, out = triple
        idle = self.idle[self.jobs[i]]
        for j, predicted in enumerate((a, b, min(a, b), max(a, b), idle)):
            if predicted != out:
                self.allowed &= ~(1 << j)

    def activity(self, side, tick, amount):
        if amount:
            self.latest[side] = max(self.latest[side], tick)
            self.busy[side] += amount

    def receive(self, tick, events):
        for i, tag, when, seen, value in events:
            if not when <= seen < tick:
                raise ValueError("future record")
            if tag == "job":
                self.jobs[i] = value
            elif tag == "load":
                self.loads[i] = value
                for j, amount in enumerate(value):
                    self.activity(j, when, amount)
            else:
                j = 2 if tag == "take" else self.labels.index(tag)
                if j < 2:
                    self.activity(j, when, 1)
                row = self.triples.setdefault(i, [None] * 3)
                row[j] = when - 4 * i
                if None not in row:
                    self.narrow(i, row)
        while self.advanced in self.jobs and self.advanced in self.loads:
            q = self.jobs[self.advanced]
            for j, b in enumerate(self.loads[self.advanced]):
                z = self.z[j]
                if self.engine == "queue":
                    self.z[j] = max(z + self.idle[q] + b - 4, 0)
                elif self.engine == "heat":
                    self.z[j] = (z + b + q) // 2
                else:
                    raise ValueError("unknown mechanism")
            self.advanced += 1

    def decide(self, alternatives):
        single = self.allowed.bit_length() - 1 if self.allowed.bit_count() == 1 else -1
        return [alternatives[i] if i >= 0 else -1 for i in (single, pick(self.latest), pick(self.busy))]

    def issue(self, tick, events):
        self.receive(tick, events)
        if 4 * self.advanced != tick:
            raise ValueError("incomplete demand history")
        results = [self.decide(predictions(s + self.z[0], s + self.z[1], s)) for s in self.idle]
        return [self.allowed, *self.z, *self.latest, *self.busy,
                *(v for pair in zip(*results, strict=True) for v in pair)]


def serve(observer):
    for line in sys.stdin.buffer:
        op, value, data = json.loads(line)
        if op == "new":
            tracks = [observer(value) for _ in range(data)]
            reply = [observer.methods, tracks[0].old]
        elif op == "before":
            reply = [o.issue(value, rows) for o, rows in zip(tracks, data, strict=True)]
        else:
            raise ValueError("unknown input")
        print(json.dumps(reply, separators=(",", ":")), flush=True)


if __name__ == "__main__":
    serve(Observer)
