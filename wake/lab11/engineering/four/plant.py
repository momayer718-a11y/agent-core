"""Ordinary dispatch and pickup on two lines. No prediction is visible here."""

from itertools import combinations

KINDS = ("queue", "bins")
LABELS = ("A", "B")


def profiles(n):
    return tuple(tuple(int(i in late) for i in range(n))
                 for late in combinations(range(n), n//2))


def station(kind, late, second, pressure, spare):
    """Return local finish time, leftover stock and ordinary movement count."""
    if kind == "queue":
        waiting = ["local"] * (late + int(second and pressure)) + ["public"]
        for beat in (1, 2):
            if waiting.pop(0) == "public":
                return beat, 0, beat
        return None, 0, 2
    if kind != "bins":
        raise ValueError("Unknown equipment")
    # First visit: a single unit now or two later. Second visit: one
    # delivery now, possibly claimed first by recurring local work.
    stock, moves = spare, 0
    receipts = (1, 0) if second or not late else (0, 2)
    for beat, quantity in enumerate(receipts, 1):
        stock += quantity
        moves += quantity
        if second and pressure and beat == 1:
            stock -= 1
            moves += 1
        if stock:
            return beat, stock-1, moves+1
    return None, stock, moves


def collect(ends, outlet):
    if outlet in LABELS:
        return ends[outlet]
    if outlet == "both":
        return None if None in ends.values() else max(ends.values())
    if outlet == "either":
        return min((x for x in ends.values() if x is not None), default=None)
    raise ValueError("Unknown outlet")


class Plant:
    def __init__(self, kind, a, b, outlet, off=(), dock=()):
        self.kind = kind
        self.lines = {"A": a, "B": b}
        self.outlet = outlet
        self.off = off
        self.dock = dict(dock)
        self.stock = {k: [0]*len(a) for k in (*LABELS, "other")}

    def step(self, q, tick, second=False, pressure=False):
        ends, moves = {}, {}
        for key, pattern in self.lines.items():
            at, self.stock[key][q], moves[key] = station(
                self.kind, pattern[q], second, pressure, self.stock[key][q])
            ends[key] = None if at is None else tick+at
        if self.outlet == "other":
            # A third independent producer under the same workload as A.
            at, self.stock["other"][q], _ = station(
                self.kind, self.lines["A"][q], second, pressure, self.stock["other"][q])
            sent = None if at is None else tick + at
        else:
            active = {k: None if k in self.off else t for k, t in ends.items()}
            sent = collect(active, self.outlet)
        pickup = None if sent is None else sent+2
        if not second and pickup is not None and q in self.dock:
            # A local collection timetable. A parcel must already be present.
            pickup = max(sent+1, tick+self.dock[q])
        taken = pickup is not None and pickup <= tick+5
        return dict(q=q, start=tick, sent=ends, moves=moves, pickup=pickup if taken else None,
                    answer=("parcel"+str(q)) if taken else "unfilled", deadline=tick+5)


def warm(plant, n):
    return [plant.step(q, 6*q) for q in range(n)]


def record(kind, a, b, outlet, pressure, order, off=(), dock=()):
    plant = Plant(kind, a, b, outlet, off, dock)
    n = len(a)
    trace = warm(plant, n)
    for j, q in enumerate(order):
        trace.append(plant.step(q, 6*n+1+6*j, True, pressure))
    return trace


def footprint(trace):
    return [(row["q"], row["pickup"]) for row in trace if row["pickup"] is not None]


def causes(kind, a, b, outlet, pressure, order, observed, dock=()):
    """Only the scorer changes a line's access to the outlet, in fresh copies."""
    original = footprint(observed)
    effects = {}
    for off in ("A", "B", "AB"):
        twin = record(kind, a, b, outlet, pressure, order, tuple(off), dock)
        effects[off] = (footprint(twin) != original)
    active = "".join(k for k in LABELS if effects[k])
    return active or "-", effects["AB"]


def training(kind, n):
    traces = []
    for same in profiles(n):
        trace = record(kind, same, same, "A", False, tuple(range(n)))
        traces.append(trace)
    return traces
