"""Two independent supplies and a one-place press, advanced in physical ticks."""

from collections import namedtuple
from itertools import product

Job = namedtuple("Job", "at wait prep send start done known")
WINDOW = 16
MODES = {"stay": (0, 2), "move": (4, 2), "short": (0, 1)}
DELAYS = (0, 10, 32, 64)


def check(ok, reason):
    if not ok:
        raise AssertionError(reason)


def calendars(n):
    return product(product((0, 1), repeat=2*n), (0, 1), DELAYS)


def pair(slot, prep, early, wait, other, lag):
    origin = slot*WINDOW
    arrivals = (origin-early, origin+other[0])
    requests = (arrivals[0]+prep+wait, arrivals[1])
    effort = (1, other[1])
    ready = origin-1
    start = [None, None]
    finish = [None, None]
    busy = None
    line = []
    for t in range(origin-1, origin+WINDOW-1):
        if busy is not None and t-start[busy] == effort[busy]:
            finish[busy] = t
            busy = None
        entering = [k for k in (1, 0) if requests[k] == t]
        if len(entering) == 2:
            ready = t+3
        line.extend(entering)
        if busy is None and line and t >= ready:
            busy = line.pop(0)
            start[busy] = t
        if None not in finish:
            break
    check(None not in finish and not line and busy is None, "unfinished window")
    check(finish[0] <= start[1] or finish[1] <= start[0], "overlap")
    return (Job(arrivals[0], wait, prep, requests[0], start[0], finish[0], finish[0]+lag),
            Job(arrivals[1], 0, 0, requests[1], start[1], finish[1], finish[1]))


def old(use_habit=True, long_prep=4, long_wait=None):
    rows = [pair(0, 0, 0, 0, (4, 2), 0), pair(1, 0, 0, 0, (0, 2), 0)]
    x, y = [j[0] for j in rows]
    wait = 2 if use_habit and y.done-y.at > x.done-x.at else 0
    for slot in range(2, 10):
        long = (slot-2) % 4 >= 2
        active = long_wait if long and long_wait is not None else wait
        rows.append(pair(slot, long_prep if long else 0, int(slot in (7, 9)),
                         active, (0, 2), 0))
    return tuple(rows)


def middle(pattern, flip, lag, mode, wait, long_prep=4, long_wait=None):
    rows = []
    for i, early in enumerate(pattern):
        long = (i+flip) % 2 == 1
        active = long_wait if long and long_wait is not None else wait
        for e in (0, early):
            rows.append(pair(10+len(rows), long_prep if long else 0, e, active, MODES[mode], lag))
    return tuple(rows)


def end(length, wait, mode):
    return tuple(pair(slot, 0, 0, wait, MODES[mode], 0) for slot in range(length, length+3))


def legacy(rows, cut):
    # Physical history -> own adjacent arrival gaps and elapsed times. No dates or IDs.
    jobs = [p[0] for p in rows]
    check(jobs[-1].send < cut and all(j.at < cut for j in jobs), "future work")
    return tuple((j.at-p.at, j.wait, j.send-j.at-j.wait,
                  j.done-j.send if j.known <= cut else None)
                 for p, j in zip(jobs, jobs[1:]))


def first_return(left, right, cut):
    # The first local arrival at which the receipt difference is readable is
    # distinct from the instant the first of the two receipts reaches the worker.
    distinct = [min(a[0].known, b[0].known) for a, b in zip(left, right, strict=True)
                if (a[0].known, a[0].done) != (b[0].known, b[0].done)]
    at = min(distinct, default=None)
    visits = [p[0].at for p in left]+[cut]
    opportunity = next((t for t in visits if at is not None and t >= at), None)
    return at, opportunity
