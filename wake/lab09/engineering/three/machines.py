"""Synthetic apparatus. Controller-side definitions stay out of the monitor."""

from itertools import permutations

DEVICES = ("tank", "wheel", "window")
DELIVERY = ("clear", "edge", "late", "overtake", "anchors", "half", "weave", "silent")
PERMS = tuple(permutations(range(3)))
CONFIG = {
    "dev": (("000101110001", "110010001101"), "abcabcabcabc", (3, 5, 7)),
    "test": (("101100100011", "001110101100"), "abccbabcaacb", (4, 6, 8)),
}
BASE = (10, 20, 30)


def lag(profile, r, i, src):
    if profile == "clear":
        return 0
    if profile in ("edge", "late"):
        return (1 if profile == "edge" else 8) if src == "y" else 0
    if profile == "overtake":
        if src == "x":
            return 4 if (r+i) % 3 == 0 else 0
        return 7 if (r+i) % 2 else 0
    if profile == "anchors":
        return None if src == "x" and r % 3 != 1 else 0
    if profile == "half":
        return None if src == "y" and (r+i) % 2 else 0
    if profile == "weave":
        return (2*r+i) % 9 if src == "x" else (5*r+2*i) % 10
    if profile == "silent":
        return 0 if src == "x" else None
    raise ValueError("unknown delivery")


class Lane:
    def __init__(self, device, index, word):
        self.device = device
        self.index = index
        self.word = word
        self.x = []
        self.y = []
        self.level = 0
        self.orientation = 0
        self.occupancy = []

    def answer(self):
        gap = 0
        if self.device == "tank":
            gap = self.level
        elif self.device == "wheel" and self.y:
            gap = self.orientation ^ self.x[-2]
        elif self.device == "window":
            gap = int(any(self.occupancy[-3:]))
        return BASE[self.index]+gap

    def advance(self, flip):
        x = int(self.word[(len(self.x)+3*self.index) % len(self.word)])
        self.x.append(x)
        if len(self.x) == 1:
            self.orientation = x
        if len(self.x) < 3:
            return (("x", x),)
        if self.device == "tank":
            y = x ^ flip
            self.level += x-y
        elif self.device == "wheel":
            y = (self.x[-2] ^ self.x[-3]) ^ flip
            self.orientation ^= y
        elif self.device == "window":
            busy = self.x[-2] | self.x[-3]
            y = busy ^ flip
            self.occupancy.append(y != busy)
        else:
            raise ValueError("unknown device")
        self.y.append(y)
        return (("x", x), ("y", y))


def old_work(device):
    lanes = [Lane(device, i, "00010111") for i in range(3)]
    labels = [[] for _ in lanes]
    for t in range(18):
        i = t % 3
        labels[i].append(lanes[i].answer())
        for lane in lanes:
            lane.advance(0)
    return [[lane.x, lane.y, label] for lane, label in zip(lanes, labels, strict=True)]


def streams(stage):
    words, _, starts = CONFIG[stage]
    for number, _ in enumerate(words):
        for profile in DELIVERY:
            yield (number, profile, "clean", -1, 0)
            for mode in ("once", "twice"):
                for target in range(3):
                    for j in starts:
                        yield (number, profile, mode, target, j)


def episodes(stage, groups):
    # Request permutations and invisible output shifts share identical meter streams.
    for slot, (_, _, mode, target, j) in enumerate(groups):
        variants = [(mode, target, j)]
        if mode == "clean":
            variants.extend(("hidden", lane, t) for lane in range(3) for t in CONFIG[stage][2])
        for kind, lane, start in variants:
            for perm in range(6):
                yield (slot, kind, lane, start, perm)


def updates(stage, device, groups):
    """Yield a batch of current events only when the coordinator advances."""
    states = [[Lane(device, i, CONFIG[stage][0][group[0]]) for i in range(3)]
              for group in groups]
    for r in range(1, 13):
        # The old answer is scored using the physical state before this update.
        yield [[lane.answer() for lane in trio] for trio in states]
        current = []
        for slot, (group, trio) in enumerate(zip(groups, states, strict=True)):
            _, profile, mode, target, j = group
            for i, lane in enumerate(trio):
                hit = i == target and (r == j or (mode == "twice" and r == j+1))
                for src, value in lane.advance(int(hit)):
                    offset = lag(profile, r, i, src)
                    if offset is not None:
                        tick = 3*r+2
                        current.append((slot, i, src, tick, tick+offset, value))
        yield current


def questions(stage, r):
    return [perm[ord(CONFIG[stage][1][r-1])-ord("a")] for perm in PERMS]
