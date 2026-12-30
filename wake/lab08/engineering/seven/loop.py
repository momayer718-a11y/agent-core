"""Repeat ordinary arrivals, retain the option to learn from a blocked waiver."""

from itertools import product

from archive import Archive, Sheet, digits
from cart import arrows
from plant import WIRES, require, simulate
from reader import Reader
from recurrence import Recurrence
from scope import LOCAL, Search, reread


RULES = (*LOCAL, "keep", "now", "oracle")


def orderings(held):
    x, y = ((11, 15, 27, 47), (11, 35, 39, 47)) if held else ((2, 4, 6, 12), (2, 8, 10, 12))
    order = (2, 0, 1, 3) if held else (0, 1, 2, 3)
    times = [tuple(a[k] for k in order) for a in (x, y)]
    n = 5 if held else 4
    for wire, first, lag, dock, word in product(WIRES, (0, 1), range(1, 5 if held else 4),
                                                (0, 1), product(range(2), repeat=n)):
        meta = dict(wire=digits(wire), first=first, prefix=6 * n - 5, lag=lag, dock=dock,
                    tempo=digits(word), order=digits(order))
        meters = [(10,) * 4] * 12 + [times[b] for b in word] * 6
        yield meta, arrows(wire, meters, 227 if held else 157, lag, dock)


def generate(held=False):
    tag = "repeat" if held else "loop"
    book = Archive(tag, "wire first prefix lag dock tempo order")
    book.tables["edits"] = Sheet("id pos depth wait omit_depth omit mute_depth mute")
    checks = Recurrence()
    n = 0
    for i, (meta, items) in enumerate(orderings(held)):
        paths, minds = {}, {}
        for mode in RULES:
            if mode in LOCAL:
                agent = minds[mode] = Search(mode)
            else:
                agent = Reader("now" if mode == "now" else "keep")
            paths[mode], _ = simulate(items, agent, False, mode == "oracle")
        checks.record(i, items, len(meta["tempo"]), meta["lag"], meta["dock"], paths, minds)
        book.record(i, meta, items, paths, reread(items, paths["echo"]))
        n += 1
    require(n == (3072 if held else 1152), "period grid")
    return {**book.result(), **checks.export(tag)}
