"""Past personal service times only. No knowledge of the circuit or the calendar."""

from functools import lru_cache

from splitsets import minimal


def members(bits):
    while bits:
        low = bits & -bits
        yield low.bit_length()-1
        bits -= low


@lru_cache(maxsize=32768)
def short_rules(width, fast, slow):
    if fast & slow:
        return ()
    delta = {x ^ y for x in members(fast) for y in members(slow)}
    rules = minimal(width, [list(members(d)) for d in sorted(delta)])
    return tuple(sum(1 << c for c in cols) for cols in rules)


@lru_cache(maxsize=4096)
def matching(width, x, mask):
    return sum(1 << j for j in range(1 << width) if not (x ^ j) & mask)


def vote(width, x, fast, slow, rules):
    if not rules:
        return "C"
    found = set()
    for rule in rules:
        group = matching(width, x, rule)
        if fast & group and slow & group:
            return "C"
        found.add("F" if fast & group else "S" if slow & group else "U")
    if "F" in found and "S" in found:
        return "D"
    return "U" if "U" in found else found.pop()


class Worker:
    def __init__(self, width, arm):
        self.width = width
        self.arm, _, self.change = arm.partition("_")
        self.belt = []
        self.fast = self.slow = 0
        self.count = 0
        self.edit = ()

    def rules(self):
        if self.arm == "exact":
            return ((1 << self.width)-1,)
        if self.arm not in ("one", "M"):
            raise ValueError(self.arm)
        rules = short_rules(self.width, self.fast, self.slow)
        return rules[:1] if self.arm == "one" else rules

    def choose(self, x):
        if self.arm == "keep":
            return 0, "-"
        if self.arm == "lift":
            return 1, "-"
        if self.arm == "ever":
            return int(bool(self.slow)), "-"
        if self.arm == "raw":
            return x & 1, "-"
        reason = vote(self.width, x, self.fast, self.slow, self.rules())
        return int(reason == "S"), reason

    def intervene(self):
        # The first comparison receipt and all physical costs remain fixed.
        cold = self.belt[0][2]
        i = max(k for k, (_, _, fee) in enumerate(self.belt) if fee > cold)
        j = max(k for k, (_, _, fee) in enumerate(self.belt) if k and fee <= cold)
        a, x, high = self.belt[i]
        b, y, low = self.belt[j]
        self.edit = self.count, a, b
        if self.change == "drop":
            self.belt.pop(i)
        elif self.change == "swap":
            self.belt[i], self.belt[j] = (a, x, low), (b, y, high)
        elif self.change == "reverse":
            self.belt[1:] = self.belt[:0:-1]
        else:
            raise ValueError(self.change)
        self.fast = self.slow = 0
        for _, reading, fee in self.belt:
            self.remember(reading, fee)

    def arrive(self, x):
        action, reason = self.choose(x)
        if action and self.change and not self.edit:
            self.intervene()
            action, reason = self.choose(x)
        return action, reason

    def remember(self, x, cost):
        if cost > self.belt[0][2]:
            self.slow |= 1 << x
        else:
            self.fast |= 1 << x

    def complete(self, x, action, cost):
        if not action:
            self.belt.append((self.count, x, cost))
            self.remember(x, cost)
        self.count += 1
