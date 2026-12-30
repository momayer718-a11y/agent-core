"""Closed synthetic transport systems. Only the scorer constructs these."""

from itertools import product
from typing import NamedTuple


START = 48
CAPACITY = 3
WORLDS = {"belt": (5, 9), "lift": (4, 7)}
NEIGHBORS = ("sync", "pace", "early", "late", "queue")
REPORTS = ("live", "lag", "hole")


class Case(NamedTuple):
    world: str
    distance: int
    gap: int
    wait: int
    rush: int
    drive: str
    neighbor: str
    lead: str
    link: str
    report: str


def first_grid():
    for world, lengths in WORLDS.items():
        for row in product(lengths, (56, 60, 64), (6, 12, 16), (0, 1),
                           ("normal", "pause"), NEIGHBORS, "ab",
                           ("direct", "bypass"), REPORTS):
            yield Case(world, *row)


def clockwork(c, t):
    g = c.gap
    regular = t % 4 == 0
    busy = c.rush and g + c.wait <= t < g + c.wait + 8
    request = (regular and t != g) or busy
    alternate = {
        "sync": request,
        "pace": regular,
        "early": regular and t != g - 4,
        "late": regular and t != g + 4,
        "queue": regular or t == g + 2,
    }[c.neighbor] or busy
    turn = t % 4 != 2 and not (c.drive == "pause" and t in (g + 1, g + 5))
    return int(request), int(alternate), int(turn)


class Mill:
    """Three separately circulating sets of carts. No decision input."""

    def __init__(self, case, calendar):
        self.case = case
        self.calendar = calendar
        self.rows = [[], [], []]
        self.next_tick = -START

    def tick(self, t, stop="-"):
        if t != self.next_tick or stop not in ("-", "a", "b"):
            raise ValueError("unexpected time or stop")
        self.next_tick += 1
        c = self.case
        request, other, turn = self.calendar(c, t)
        step = 1 if c.world == "belt" else turn
        demand = (request, other) if c.lead == "a" else (other, request)
        picked, returned = [], []
        for name, row, q in zip("abx", self.rows, demand + (request,)):
            ok = int(name != stop and q and len(row) < CAPACITY)
            picked.append(ok)
            old = len(row)
            row[:] = [n - step for n in row if n > step]
            returned.append(old - len(row))
            if ok:
                row.append(c.distance)
        outlet = c.lead if c.link == "direct" else "x"
        y = picked["abx".index(outlet)]
        return request, y, turn, returned[0], returned[1]


def warm(c, calendar):
    mill = Mill(c, calendar)
    for t in range(-START, 0):
        mill.tick(t)
    archive = [mill.tick(t) for t in range(START)]
    return mill, archive


def impact(c, calendar):
    """Replay three fresh worlds, never overwrite an ordinary timeline."""
    y = []
    for name in ("-", "a", "b"):
        mill, _ = warm(c, calendar)
        y.append(mill.tick(START, name)[1])
    truth = "".join(k for k, v in zip("ab", y[1:]) if v != y[0])
    return "".join(map(str, y)), truth or "-"


def seen(report, t):
    """Occurrence t is reported at this closing tick, or never."""
    if t < START:
        return t
    if report == "hole" and t % 4 == 1:
        return None
    if report not in REPORTS:
        raise ValueError("unknown reporting rule")
    return t + 4 * (report == "lag")
