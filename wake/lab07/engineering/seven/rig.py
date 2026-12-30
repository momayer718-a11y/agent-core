"""Upstream mechanics. All per-job timestamps are relative to plate arrival."""

from functools import lru_cache
from heapq import heappop, heappush
from itertools import combinations, product
from typing import NamedTuple

from spring import Spring


def require(ok, why):
    if not ok:
        raise AssertionError(why)


class Rig(NamedTuple):
    m: int
    left: int
    right: int | None
    sign: int
    tape: str
    w: int
    k: int
    r: int
    d: int
    c: int
    lag: int

    def kind(self):
        return "one" if self.right is None else "two"

    def count(self):
        return 2 * (1 << self.m) + 1


class Job(NamedTuple):
    pattern: int
    release: int
    wait: int
    air: int
    finish: int
    exit: int
    known: int


def layout(m):
    return [(i, None) for i in range(m)] + list(combinations(range(m), 2))


def development():
    for (i, j), sign, tape in product(layout(4), (1, -1), ("still", "count", "turn", "link")):
        yield Rig(4, i, j, sign, tape, 6, 2, 8, 3, 9, 0)


DEV_PATHS = (6, 12, 15)


def gray(x):
    return x ^ (x >> 1)


def word(m, tape, index):
    size = 1 << m
    j = index % size
    if tape == "still":
        return size-1
    if tape == "count":
        return j
    if tape == "turn":
        return gray((j + size//4) % size)
    if tape == "link":
        x = gray(j)
        return ((x & ~2) | ((x & 1) << 1)) if index < size else x
    if tape == "stride":
        return (5*j + 3) % size
    if tape == "reverse":
        return size-1-gray(j)
    raise ValueError("unknown plate sequence")


@lru_cache(maxsize=64)
def pins(m, x):
    return tuple(1 if x & (1 << j) else -1 for j in range(m))


def clearance(rig, code):
    gauges = pins(rig.m, code)
    anchor = rig.sign if rig.right is None else rig.sign * gauges[rig.right]
    return rig.k * (abs(gauges[rig.left] - anchor) - 1)


def make_job(rig, i, code, delay):
    leave = clearance(rig, code)
    penalty = rig.c if delay < leave else 0
    air = min(rig.r, max(0, (delay - leave)//2))
    finish = delay + rig.d + rig.r - air + penalty
    known = finish + 64 * (i % 3) * rig.lag
    require(0 < finish < 56 and leave + penalty < 56, "upstream overlap")
    return Job(code, leave, delay, air, finish, leave + penalty, known)


def note(m, job):
    return pins(m, job.pattern), job.wait, job.air, job.finish-job.wait


def run(rig, factory=Spring):
    drive = factory(rig.m, rig.w, rig.d+rig.r)
    pending = []
    rows = []
    for i in range(rig.count()):
        while pending and pending[0][0] <= 64*i:
            _, j = heappop(pending)
            drive.receive(*note(rig.m, rows[j]))
        code = word(rig.m, rig.tape, i)
        delay = drive.choose(pins(rig.m, code))
        require(type(delay) is int and delay in (0, rig.w), "unknown response")
        job = make_job(rig, i, code, delay)
        rows.append(job)
        heappush(pending, (64*i+job.known, i))
    return rows


def mask(flags):
    return sum(1 << i for i, yes in enumerate(flags) if yes)


def waiting(rows):
    return mask(r.wait for r in rows)


def expand(rig, bits):
    require(0 <= bits < 1 << rig.count(), "out of bounds mask")
    return [make_job(rig, i, word(rig.m, rig.tape, i), rig.w * ((bits >> i) & 1))
            for i in range(rig.count())]


def inputs(rig, rows, i):
    """Audit only. Reconstruct the delivered prefix without rerunning a rule."""
    known = sorted((64*j+r.known, j) for j, r in enumerate(rows[:i]) if 64*j+r.known <= 64*i)
    return [(j, note(rig.m, rows[j])) for _, j in known]
