"""Two otherwise separate jobs use one restartable starter. One unit of service."""

from itertools import product
from typing import NamedTuple

from localrule import next_wait


class Site(NamedTuple):
    reset: int
    fixed: str
    order: str
    warm: int
    clash: int
    tail: int
    offset: int


POLICIES = ("now", "always", "onlyA", "onlyB", "erase", "one", "three",
            "keep", "wrong", "rotate", "splice")


def require(ok, detail):
    if not ok:
        raise ArithmeticError(detail)


def grid(held):
    lengths, tails, warm = ((6, 13, 22), (5, 18), (2, 0)) if held else ((4, 9, 14), (3, 12), (2,))
    for row in product(range(3), "AB", ("A", "B", "AB", "BA"), warm, lengths, tails, range(-2, 3)):
        yield Site(*row)


def calendar(c):
    offsets = [2, -2][:c.warm] + [0] * c.clash + [c.offset] * c.tail
    for i, shift in enumerate(offsets):
        t = 12 * i + 3
        yield (t, t + shift) if c.fixed == "A" else (t + shift, t)


def serve(reset, priority, i, arrivals, waits):
    submitted = [a + w for a, w in zip(arrivals, waits)]
    queue = [0, 0]
    if submitted[0] == submitted[1]:
        first = "AB".index(priority[i % len(priority)])
        queue[first] = reset
        queue[1 - first] = reset + 1
    finished = [s + q + 1 for s, q in zip(submitted, queue)]
    require(finished[0] != finished[1], "double booking")
    return tuple((a, s, f) for a, s, f in zip(arrivals, submitted, finished))


def perturb(past, misplace, splice):
    """Scoring controls only. Never draw a completion from another side."""
    if misplace and len(past) >= 2:
        elapsed = [f - s for _, s, f in past]
        return tuple((a, s, s + duration)
                     for (a, s, _), duration in zip(past, elapsed[-1:] + elapsed[:-1]))
    if splice is not None and len(past) > splice:
        a, s, f = past[splice]
        duration = min(y - x for _, x, y in past[:splice])
        require(a == s and f - s > duration + 1, "not a trigger")
        return tuple(past[:splice]) + ((a, s, s + duration),) + tuple(past[splice + 1:])
    return tuple(past)


def play(c, policy, fixes=None, forced=None, reader=None):
    # No decision is fed a simultaneous outcome. Both are filed before service.
    past = [[], []]
    for i, arrivals in enumerate(calendar(c)):
        waits = []
        for side, now in enumerate(arrivals):
            require(not past[side] or past[side][-1][2] <= now, "outstanding work")
            if forced is not None:
                delay = forced[i][side]
            elif policy in ("now", "always", "onlyA", "onlyB"):
                delay = int(i > 0 and policy in ("always", "only" + "AB"[side]))
            else:
                splice = fixes[1] if fixes and fixes[0] == side else None
                known = perturb(past[side], policy == "wrong", splice)
                if policy == "erase":
                    known = ()
                if reader is None:
                    length = {"keep": None, "one": 1}.get(policy, 3)
                    delay = next_wait(known, now, length)
                else:
                    delay = reader(known, now)
            require(delay in (0, 1) and (i or not delay), "invalid action")
            waits.append(delay)
        for side, job in enumerate(serve(c.reset, c.order, i, arrivals, waits)):
            past[side].append(job)
    return tuple(tuple(row) for row in past)


def actions(run):
    return [(a[1] - a[0], b[1] - b[0]) for a, b in zip(*run)]


def switch(run):
    # Earliest decision by original arrival, choosing A only to break a tie.
    events = [(a, s, i) for s, row in enumerate(run) for i, (a, sub, _) in enumerate(row)
              if sub > a]
    if not events:
        return None
    _, s, i = min(events)
    require(i >= 2, "trigger without a prior floor")
    return s, i - 1


def contrasts(c):
    paths = {p: play(c, p) for p in POLICIES if p not in ("rotate", "splice")}
    main = paths["three"]
    w = actions(main)
    paths["rotate"] = play(c, "rotate", forced=w[:1] + w[-1:] + w[1:-1])
    change = switch(main)
    paths["splice"] = play(c, "splice", fixes=change)
    require(paths["erase"] == paths["now"], "erasure")
    require(tuple(map(sum, zip(*actions(paths["rotate"])))) == tuple(map(sum, zip(*w))),
            "changed delay budget")
    return paths, change


def compact(run):
    # Per round, record outside and queue times for A, then for B.
    return "/".join("".join(f"{s - a}{f - s - 1}" for a, s, f in pair) for pair in zip(*run))
