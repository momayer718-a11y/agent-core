"""Two ordinary service processes. No learner and no access to a future failure."""

import hashlib
import random
from dataclasses import dataclass
from heapq import heapify, heapreplace

CUT = 180
DEV = range(61, 67)
HELD = range(51001, 51321)
MODES = ("gate", "steady", "both", "decoy", "late", "shadow", "quiet")
DEVICES = ("cart", "tank")


def stream(seed, key):
    raw = hashlib.sha256(f"{seed}/{key}".encode()).digest()
    return random.Random(int.from_bytes(raw, "big"))


def first(seed):
    times, loads, gate = (stream(seed, tag) for tag in ("opening", "sizes", "passer"))
    rows = tuple(
        (7 + i * 17 + times.randrange(2), loads.randint(4, 7)) for i in range(10)
    )
    start = gate.randint(0, 163)
    return rows, (start, start + gate.randint(2, 8))


def training(seed):
    times, loads = stream(seed, "old-times"), stream(seed, "old-sizes")
    return tuple(
        (7 + i * 17 + times.randrange(2), loads.randint(4, 7)) for i in range(64)
    )


def after(seed, *, quiet=False):
    times, loads = stream(seed, "rush" if not quiet else "wide"), stream(seed, "needs")
    tick = 184
    rows = []
    for i in range(22):
        if i:
            tick = (
                184 + 17 * i + times.randrange(2)
                if quiet
                else tick + times.randint(1, 4)
            )
        rows.append((tick, loads.randint(4, 7)))
    return tuple(rows)


@dataclass(frozen=True)
class Log:
    take: tuple[int, ...]
    free: tuple[int, ...]


@dataclass(frozen=True)
class Sight:
    """What the reader gets. No route bits, appointments or job sizes."""

    take: tuple[int, ...]
    free: tuple[tuple[int, ...], tuple[int, ...]]
    through: tuple[int, int]


def ready(t, gate, stall):
    if gate and gate[0] <= t < gate[1]:
        t = gate[1]
    # Scoring only. Hold back one naturally due delivery for one tick.
    if t == stall:
        t += 1
        if gate and gate[0] <= t < gate[1]:
            t = gate[1]
    return t


def operate(kind, rows, gate=None, stall=None):
    take, free = [], []
    last = 0
    if kind == "cart":
        idle = [0, 0]
        heapify(idle)
        for request, work in rows:
            last = ready(max(request, last, idle[0]), gate, stall)
            take.append(last)
            heapreplace(idle, last + work)
            free.append(last + work)
    elif kind == "tank":
        stock = 9
        full = None
        for request, work in rows:
            t = ready(max(request, last, last + work - stock), gate, stall)
            if full is not None and full <= t:
                free.append(full)
            stock = min(9, stock + t - last) - work
            assert 0 <= stock < 9
            last = t
            take.append(t)
            full = t + 9 - stock
        if full is not None:
            free.append(full)
    else:
        raise ValueError("unknown device")
    return Log(tuple(take), tuple(sorted(free)))


def blocked(mode, lane, position, gate):
    if mode == "both" or (mode not in ("steady", "decoy") and lane == position):
        return gate
    return None


def lines(kind, rows, mode, position, gate):
    return tuple(
        operate(kind, rows, blocked(mode, s, position, gate)) for s in range(2)
    )


def observe(logs, meter, mode, position, gate):
    free = []
    through = []
    for lane, log in enumerate(logs):
        report = log.free
        if mode == "decoy" and lane == position:
            report = tuple(ready(t, gate, None) for t in report)
        delay = 64 if mode == "late" and lane == position else 0
        limit = CUT - 1 - delay
        through.append(limit)
        free.append(tuple(t for t in report if t <= limit))
    return Sight(
        tuple(t for t in logs[meter].take if t < CUT), tuple(free), tuple(through)
    )


def past(kind, seed):
    archive = operate(kind, training(seed))
    assert len(archive.take) == len(archive.free) == 64
    return Sight(archive.take, (archive.free, archive.free), (archive.free[-1],) * 2)


def grade(kind, rows, mode, position, gate, logs, meter):
    """Only this independent scoring fork sees the actual external connections."""
    delivery = 1 - meter if mode == "shadow" else meter
    outside = logs[delivery].take
    changed = []
    for s in range(2):
        other = list(logs)
        other[s] = operate(
            kind, rows, blocked(mode, s, position, gate), logs[s].take[0]
        )
        assert other[s].take != logs[s].take
        if other[delivery].take != outside:
            changed.append(s)
    assert len(changed) == 1
    errors = tuple(
        t for (t, _), done in zip(rows, outside, strict=True) if done > t + 5
    )
    return changed[0], errors
