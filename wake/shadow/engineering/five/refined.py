"""Guarded decisions using only personal intervals, submissions and receipts."""


class Guard:
    def __init__(self, option="normal"):
        self.option = option
        self.last = self.short = self.long = None
        self.previous = self.slot = self.wait = None
        self.prices = [[0, 0, 0, 0], [0, 0, 0, 0]]

    def arrival(self, now):
        gap = now - self.last if self.last is not None else None
        first_gap = self.short is None
        self.last = now
        if gap is not None:
            self.short = gap if first_gap else min(gap, self.short)
            self.long = gap if first_gap else max(gap, self.long)
        if first_gap:
            self.slot = None
            return 0
        direction = self.short if self.option == "mirror" else self.long
        permitted = (self.long-self.short == 2 and gap == direction and
                     (self.option == "ignore" or self.previous == 2))
        self.slot = int(permitted)
        n, paid, m, waited = self.prices[1]
        cheaper = n > 0 and (paid > 3*n if m == 0 else paid*m > waited*n)
        self.wait = int(permitted and (self.option == "always" or cheaper))
        return self.wait

    def returned(self, now):
        self.previous = now - self.last
        if self.slot is not None:
            entry = self.prices[self.slot ^ int(self.option == "wrong")]
            entry[2*self.wait] += 1
            entry[2*self.wait+1] += self.previous


def wrong():
    return Guard("wrong")


def always():
    return Guard("always")


def ignore():
    return Guard("ignore")


def mirror():
    return Guard("mirror")
