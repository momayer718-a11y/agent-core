"""First experiment. This module defines the grids but runs nothing on import."""

from archive import Archive, digits
from plant import expand, line, require, simulate
from reader import Reader


RULES = "sum keep now forever current rank exact oracle".split()


def play(items, main=Reader):
    paths = {}
    edits = []
    for rule in RULES:
        if rule == "oracle":
            reader = Reader("keep")
        else:
            reader = main(rule)
        paths[rule], obs = simulate(items, reader, rule == "sum", rule == "oracle")
        if rule == "sum":
            edits = obs
    return paths, edits


def generate(held=False):
    tag = "turn" if held else "pilot"
    book = Archive(tag, "wire first prefix tempo order")
    cases = list(expand(held))
    require(len(cases) == len(set(cases)) == (2880 if held else 864), "grid")
    for i, c in enumerate(cases):
        items = line(c, held)
        meta = dict(wire=digits(c.wire), first=c.first, prefix=c.prefix,
                    tempo=c.tempo, order=digits(c.order))
        book.record(i, meta, items, *play(items))
    return book.result()
