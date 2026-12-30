"""Context-specific recovery with a local clock starting at the first arrival."""


class Worker:
    """Feed exactly one arrival and one returned service span per job."""

    def __init__(self, mode):
        self.mode = mode
        self.number = 0
        self.habit = False
        self.credit = 0
        self.released = False
        self.wait = [0, 0]

    def decide(self, time):
        i = self.number
        if i == 1:
            self.anchor = time
        if i == 2:
            self.period = time-self.anchor
        self.early = i >= 2 and time+1 == self.anchor+(i-1)*self.period
        if not self.habit:
            return 0
        if self.mode == "keep" or self.credit < 2:
            return 1
        self.released = True
        self.which = {"type": int(self.early), "parity": i % 2}.get(self.mode, 0)
        return self.wait[self.which]

    def receive(self, span):
        if self.number == 0:
            self.base = span
        elif self.number == 1:
            self.habit = span > 3*self.base
        elif not self.released:
            if span > self.base:
                self.credit = 0
            elif self.early:
                self.credit += 1
        elif span > self.base:
            if self.mode == "lock":
                self.wait[0] = 1
            if self.mode in ("global", "type", "parity"):
                self.wait[self.which] ^= 1
        self.number += 1
