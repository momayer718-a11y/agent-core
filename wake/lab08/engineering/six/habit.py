"""Local habit and first comparison. No absolute arrival date is accepted."""

from earlygaps import gaps


class Habit:
    def __init__(self, mode="exact"):
        self.mode = mode
        self.floor = None
        self.waiting = False
        self.released = False
        self.local = []
        self.low = {}
        self.key = self.last = None

    def choose(self, gap):
        self.local.append(0 if gap is None else self.local[-1] + gap)
        row = gaps(self.local[-7:], 5)[-1]
        self.last = self.key
        self.key = row["median2"] - 2 * gap if row["early"] else None
        if self.mode == "immediate":
            return 0
        return int(self.waiting and not self.released)

    def receive(self, wait, duration, elapsed):
        if not wait and self.floor is not None and duration > self.floor + 1:
            self.waiting = True
        self.floor = duration if self.floor is None else min(self.floor, duration)
        if not wait or self.mode in ("keep", "immediate") or elapsed is None:
            return
        key = self.last if self.mode == "older" else self.key
        if key is None:
            return
        if self.mode == "pooled":
            key = 1
        observation = duration if self.mode == "finish" else elapsed
        if key in self.low and observation < self.low[key]:
            self.released = True
        self.low[key] = min(observation, self.low.get(key, observation))
