"""Interpret a short gap only at the next decision, with a learned speed floor."""

from clockwork import Clock


class Receiver(Clock):
    def __init__(self, policy):
        super().__init__(policy)
        self.best = None

    def choose(self, gap):
        vote = super().choose(gap)
        # Include this return only after comparison to earlier ones.
        if self.received and self.received[1] is not None:
            value = self.received[1]
            self.best = value if self.best is None else min(self.best, value)
        return vote

    def compare(self, arriving, reading):
        if self.kind == "keep" or self.diffs[-1] <= 0 or arriving >= 0:
            return
        amount = -arriving
        prior = self.ledger.get(amount)
        faster = prior is not None and reading < prior
        at_floor = self.best is not None and reading <= self.best
        if self.kind == "bounce":
            stop = faster
        elif self.kind == "loose":
            stop = at_floor
        elif self.kind == "fixed":
            stop = faster and reading == 1
        else:
            stop = faster and at_floor
        if stop:
            self.stopped = True
        if prior is None or reading < prior:
            self.ledger[amount] = reading
