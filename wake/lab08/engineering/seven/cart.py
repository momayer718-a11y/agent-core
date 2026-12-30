"""The next load rides a returning cart. Neither route nor lag is announced."""

from itertools import product
from typing import NamedTuple

from archive import Archive, Sheet, digits
from memory import Tables
from plant import Arrival, WIRES, ORDERS, require, simulate
from reader import Reader


RULES = "link covered prev today ranklink permanent static keep now oracle".split()
COLUMNS = " ".join(k + str(j) for j in (1, 2, 3) for k in ("live", "yes", "no", "empty", "drop"))


class Cart(NamedTuple):
    wire: tuple
    first: int
    prefix: int
    lag: int
    dock: int
    tempo: int
    order: tuple


def grid(held):
    order = (0, 1, 3, 2) if held else (0, 1, 2, 3)
    shifts = [o[j:] + o[:j] for o in (order, order[::-1]) for j in range(4)]
    for values in product(WIRES, (0, 1), (0, 24, -24),
                          (1, 2) if held else (1,), (0, 1), (0, 1), shifts):
        yield Cart(*values)


def arrows(wire, meters, interval, lag, dock):
    trips = []
    contrasts = []
    for j, x in enumerate(meters):
        start = 16 + interval * j
        early = start - (6 if j < 3 else 0)
        u = sum(x[k] for k in wire)
        v = sum(x) - u
        old = contrasts[-lag] if len(contrasts) >= lag else 0
        use_v = old < 0 if dock == 0 else old > 0
        trips.append(Arrival(early, start, early + (v if use_v else u), start + max(u, v), x))
        contrasts.append(u - v)
    return tuple(trips)


def schedule(c, held):
    x, y = ((2, 4, 5, 11), (2, 7, 8, 11)) if held else ((1, 3, 4, 8), (1, 6, 7, 8))
    values = [(10,) * 4] * 12
    stride = 5 if c.prefix < 0 else 1
    for i in range(abs(c.prefix)):
        values.append(tuple(2 * x[k] for k in ORDERS[stride * i % 24]))
    values.extend([tuple(2 * x[k] + 1 for k in c.order)] * 3)
    scale, offset = (6, 3) if held else (4, 1)
    for shape in (x, y, x if c.tempo else y, x, x):
        values.append(tuple(scale * shape[k] + offset for k in c.order))
    return arrows(c.wire, values, 233 if held else 181, c.lag, c.dock)


def maker(name):
    if name in ("static", "keep", "now", "oracle"):
        return Reader({"oracle": "keep", "static": "sum"}.get(name, name))
    return Tables(name)


def conduct(items, i, windows):
    paths = {}
    notes = []
    for name in RULES:
        worker = maker(name)
        paths[name], note = simulate(items, worker, name == "link", name == "oracle")
        if name == "link":
            notes = note
            for j, facts in enumerate(worker.reports):
                windows.append(i, j, *facts)
    return paths, notes


def generate(held=False):
    tag = "cross" if held else "ride"
    book = Archive(tag, "wire first prefix lag dock tempo order")
    windows = Sheet("id pos " + COLUMNS)
    cases = list(grid(held))
    require(len(cases) == len(set(cases)) == (2304 if held else 1152), "cart count")
    for i, c in enumerate(cases):
        items = schedule(c, held)
        meta = dict(wire=digits(c.wire), first=c.first, prefix=c.prefix, lag=c.lag,
                    dock=c.dock, tempo=c.tempo, order=digits(c.order))
        book.record(i, meta, items, *conduct(items, i, windows))
    return {**book.result(), tag + "_windows.csv": windows.text()}
