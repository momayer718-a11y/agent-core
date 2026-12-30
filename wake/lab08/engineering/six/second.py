"""When yesterday's delay and today's genuine advance look the same."""

from itertools import product
from typing import NamedTuple

from book import csv_text
from clockwork import Clock
from frame import assemble
from world import require, run, visible


class Scene(NamedTuple):
    period: int
    first: int
    width: int
    reset: int
    advance: int
    other: int
    event: int
    tail: int


METHODS = ("immediate keep exact bridge carry bounce tail older mask swap "
           "toggle stop probe").split()


def grid(held):
    periods = (19, 25) if held else (18, 21)
    lengths = (0, 1, 3, 4, 6) if held else (0, 1, 2)
    paths = [(r, fresh) for r in lengths for fresh in (0, 1) if r or not fresh]
    pulses = (-2, 0, 1, 2, 3, 4) if held else (-2, 0, 1, 2, 3)
    others = (0, 1, 2) if held else (0, 2)
    for d, first, (width, reset), b, u in product(periods, (0, 1), paths, pulses, others):
        yield Scene(d, first, width, reset, b, u, 24 if held else 20, 8 if held else 6)


def calendar(c, arm, plain=False):
    plan = []
    for j in range(c.event + c.tail + 1):
        t = 8 + c.period * j
        if j >= c.event - c.width and c.reset:
            t += 2
        p = t + (4 if j < 3 else 8 * arm * (j >= 13))
        f = t - 2 * (j == 7)
        if not c.reset and c.event - c.width <= j < c.event:
            f += 2
        if j == c.event:
            f -= 0 if plain else c.advance
            p -= c.other
        plan.append((f, p) if c.first else (p, f))
    return plan


def trial(c, dates, key, value=None):
    mode = {"mask": "bounce", "swap": "bounce", "toggle": "bounce",
            "stop": "keep", "probe": "keep"}.get(key, key)

    def factory():
        return Clock(mode, c.event + 1 if key == "toggle" else None)

    def alter(j, s, current):
        if key in ("mask", "swap") and j == c.event and s != c.first:
            return value
        return current

    def force(j, s, vote, past):
        if s != c.first and j > c.event and key in ("stop", "probe"):
            if key == "probe" and j > c.event + 1:
                r = past[c.event + 1]
                return int(r.done - r.send > min(x.done - x.send for x in past[:c.event + 1]) + 1)
            return 0
        return vote

    return run(dates, c.first, True, factory, alter, force)


def family(c):
    ticks = [calendar(c, arm) for arm in (0, 1)]
    rows = [{key: trial(c, dates, key) for key in METHODS if key != "swap"} for dates in ticks]
    for arm in (0, 1):
        r = rows[1 - arm]["keep"][1 - c.first][c.event]
        rows[arm]["swap"] = trial(c, ticks[arm], "swap", r.known - r.send)
    return ticks, rows


def ordinary(c, arm):
    return trial(c, calendar(c, arm, True), "keep")


def grouping(row):
    key = row["rule"]
    yield (key, "all", "*")
    for f in ("advance", "width", "reset", "other"):
        yield (key, f, row[f])
    yield (key, "clock", str(row["reset"]) + "." + str(row["width"]))
    yield (key, "pair", str(row["advance"]) + "." + str(row["other"]))


def witnesses(records, pairs):
    # Such witnesses are cross-site comparisons of information, not of costs.
    index = {(c, arm): (i, visible(log)) for i, arm, c, log in records}
    tests = {(r["id"], r["rule"]): r for r in pairs}
    out = []
    for i, arm, c, log in records:
        if c.width == 0 or c.reset or c.advance != 0 or arm:
            continue
        j, other = index[c._replace(reset=1, advance=2), 1]
        mark = c.event + 1
        own = visible(log)
        same = int(own[:mark] == other[:mark])
        require(same and own[mark][0] + 2 == other[mark][0], "no matched return")
        out.append((i, j, same, own[mark][0] - own[mark - 1][0],
                    other[mark][0] - other[mark - 1][0],
                    *(int(tests[idx, key]["stop" + str(s)] == mark)
                      for key in ("exact", "carry", "bounce", "toggle")
                      for idx, s in ((i, 0), (j, 1)))))
    return {"twins": csv_text(("late fresh same_until_received gap_late gap_fresh "
                               "exact0 exact1 carry0 carry1 bounce0 bounce1 toggle0 toggle1"), out)}


def build(held=False):
    cases = list(grid(held))
    require(len(set(cases)) == len(cases) == (648 if held else 200), "second grid")
    return assemble("phase" if held else "short", cases, METHODS, family, ordinary,
                    grouping, witnesses)
