"""One process's local memory. No table of workloads or fixture access."""


def tight(older, latest):
    return int(latest < older)


def constant(older, latest):
    return 0


def opposite(bit):
    return 1 - bit


def same(key):
    return key


class Worker:
    """Events use the owner's own clock, with an arbitrary local origin."""

    def __init__(self, classify=tight, index=same, forget=False):
        self.classify = classify
        self.index = index
        self.forget = forget
        self.last = self.gap = None
        self.groups = {}
        self.current = None

    def arrival(self, now):
        gap = None if self.last is None else now - self.last
        group = None if self.gap is None else self.classify(self.gap, gap)
        self.last, self.gap = now, gap
        if self.forget:
            self.groups.clear()
        n, cost, m, delayed = self.groups.get(group, (0, 0, 0, 0))
        # No trial until there is local evidence that immediate work is costly.
        wait = int(n > 0 and (cost > 3*n if not m else cost*m > delayed*n))
        self.current = group, wait
        return wait

    def returned(self, now):
        group, wait = self.current
        self.current = None
        if group is None:
            return
        # Wrong-history control changes the address of the past cost only.
        slot = self.groups.setdefault(self.index(group), [0, 0, 0, 0])
        slot[2*wait] += 1
        slot[2*wait + 1] += now - self.last


def blind():
    return Worker(constant)


def erased():
    return Worker(forget=True)


def wrong():
    return Worker(index=opposite)
