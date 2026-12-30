"""Three synthetic outlets. The operator of the observer never gets this module."""

from collections import deque
from itertools import permutations, product

NAMES = "ABC"
SYSTEMS = ("loop", "bath")
START = "ABCABC"
CHANGES = (("steady", "-"), ("swap", "-")) + tuple(product(("mild", "slow"), NAMES))


class Plant:
    """A successful request borrows a holder. The bypass needs none."""

    def __init__(self, system, change="steady", target="-"):
        self.system = system
        self.change = change
        self.target = target
        self.outside = [deque() for _ in NAMES]
        self.time = 0

    def tick(self, request, deployed=False, last=False):
        i = NAMES.index(request)
        q = self.outside[i]
        available = len(q) < 3
        color = "rgb"[i] if available else "gbr"[i]
        if available:
            h = 1
            if deployed and request == self.target:
                h = {"mild": 2, "slow": 4}[self.change]
            deadline = q[0] if self.system == "bath" and q else self.time + h
            q.append(deadline)
        if self.change == "swap" and last:
            color = "gbr"[i]
        cleared = partial = 0
        for j, busy in enumerate(self.outside):
            count = 0
            while busy and busy[0] == self.time:
                busy.popleft()
                count += 1
            if count:
                if busy:
                    partial |= 1 << j
                else:
                    cleared |= 1 << j
        self.time += 1
        return color, cleared, partial


def old_records():
    for kind in SYSTEMS:
        for x in sorted(set(permutations("AABBCC"))):
            unit = Plant(kind)
            readings = [unit.tick(letter) for letter in x]
            yield {"origin": kind, "word": "".join(x),
                   "colors": "".join(r[0] for r in readings),
                   "clears": "".join(str(r[1]) for r in readings)}


def development():
    for seq in product(NAMES, repeat=7):
        yield "".join(seq)
