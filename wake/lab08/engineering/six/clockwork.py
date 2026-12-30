"""An arriving job can help interpret the preceding interval."""

from earlygaps import gaps


class Clock:
    def __init__(self, kind, flip=None):
        self.kind = kind
        self.flip = flip
        self.arrivals = []
        self.diffs = []
        self.minimum = None
        self.active = False
        self.stopped = False
        self.ledger = {}
        self.received = None
        self.last = None
        self.total = 0

    def receive(self, wait, duration, elapsed):
        if not wait and self.minimum is not None and duration > self.minimum + 1:
            self.active = True
        self.minimum = duration if self.minimum is None else min(duration, self.minimum)
        self.received = wait, elapsed

    def choose(self, gap):
        self.arrivals.append(0 if gap is None else self.arrivals[-1] + gap)
        view = gaps(self.arrivals[-7:], 5)[-1]
        dev = 0 if view["median2"] is None else view["median2"] - 2 * gap
        if self.received is not None:
            wait, elapsed = self.received
            reading = self.last if self.kind == "older" else elapsed
            if wait and reading is not None:
                self.compare(dev, reading)
            self.last = elapsed
        self.diffs.append(dev)
        self.total += dev
        return int(self.active and not self.stopped and self.kind != "immediate")

    def compare(self, arriving, reading):
        if self.kind == "keep":
            return
        past = self.diffs[-1]
        if self.kind != "tail" and past <= 0:
            return
        if self.kind == "exact":
            amount = past
        elif self.kind == "bridge":
            amount = sum(self.diffs[-2:])
        elif self.kind == "carry":
            amount = self.total
        else:
            if self.flip is not None and len(self.diffs) == self.flip and arriving in (0, -4):
                # Outside-only edit of a current reading. Keep physical times.
                arriving = -4 - arriving
            amount = -arriving
        if amount > 0:
            if reading < self.ledger.get(amount, reading):
                self.stopped = True
            self.ledger[amount] = min(reading, self.ledger.get(amount, reading))
