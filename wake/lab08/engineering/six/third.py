"""A posting board with periodic maintenance, independent of both workloads."""

from itertools import product
from typing import NamedTuple

from board_reader import Receiver
from charges import Charges
from frame import assemble
from world import Job, require, serve


class Scene(NamedTuple):
    period: int
    first: int
    old: int
    advance: int
    other: int
    cycle: int
    phase: int
    event: int
    tail: int


MODES = ("immediate keep bounce floor fixed loose older finish mask swap stop probe").split()


def grid(held):
    clocks = (2, 3, 5, 7) if held else (2, 3, 4)
    dates = (20, 23) if held else (18, 19)
    boards = [(0, 0)] + [(k, j) for k in clocks for j in range(k)]
    for d, p, old, b, u, (k, slot) in product(dates, (0, 1), (0, 2), (0, 2),
                                             (0, 1, 2) if held else (0, 2), boards):
        yield Scene(d, p, old, b, u, k, slot, 20 if held else 18, 8 if held else 6)


def calendar(c, arm):
    row = []
    for j in range(c.event + c.tail + 1):
        base = 8 + j * c.period
        a = base + (4 if j < 3 else 8 * arm * (j >= 13)) - c.other * (j == c.event)
        b = base - c.old * (j == 7) - c.advance * (j == c.event)
        row.append((b, a) if c.first else (a, b))
    return row


def run(c, dates, name, substitute=None):
    kind = {"swap": "floor", "mask": "floor", "stop": "keep", "probe": "keep"}.get(name, name)
    workers = [Receiver(kind), Receiver(kind)]
    book = [[], []]
    for j, pair in enumerate(dates):
        if j:
            require(max(side[-1].known for side in book) <= min(pair), "unfinished receipt")
        waits = []
        for s, a in enumerate(pair):
            last = book[s][-1] if j else None
            if last:
                duration = last.done - last.send
                observation = duration if name == "finish" else last.known - last.send
                if name in ("mask", "swap") and j == c.event + 1 and s != c.first:
                    observation = substitute
                workers[s].receive(last.wait, duration, observation)
            vote = workers[s].choose(a - last.arrive if last else None)
            if name in ("stop", "probe") and s != c.first and j > c.event:
                vote = 0
                if name == "probe" and j > c.event + 1:
                    first = book[s][c.event + 1]
                    vote = int(first.done - first.send > 1 + workers[s].minimum)
            require(vote in (0, 1) and (j or not vote), "invalid vote")
            waits.append(vote)
        work = serve(pair, waits, c.first, False)
        blocked = {item.send for item in work}
        for side, item in zip(book, work, strict=True):
            posted = item.done
            while posted in blocked or (c.cycle and posted % c.cycle == c.phase):
                posted += 1
            side.append(Job(item.arrive, item.wait, item.send, item.done, posted))
    return tuple(tuple(side) for side in book)


def family(c):
    times = [calendar(c, arm) for arm in (0, 1)]
    runs = [{key: run(c, dates, key) for key in MODES if key != "swap"} for dates in times]
    for arm in (0, 1):
        job = runs[1 - arm]["keep"][1 - c.first][c.event]
        runs[arm]["swap"] = run(c, times[arm], "swap", job.known - job.send)
    return times, runs


def strata(row):
    yield row["rule"], "all", "*"
    for key in ("old", "advance", "other", "period", "cycle"):
        yield row["rule"], key, row[key]
    yield row["rule"], "site", ".".join(str(row[k]) for k in ("old", "advance", "other"))


def build(held=False):
    cases = list(grid(held))
    require(len(cases) == len(set(cases)) == (864 if held else 320), "board count")
    costs = Charges()

    def collect(c):
        times, trials = family(c)
        costs.collect(c, times, trials, run, calendar)
        return times, trials

    def plain(c, arm):
        return run(c, calendar(c._replace(advance=0), arm), "keep")

    return assemble("test" if held else "board", cases, MODES, collect, plain, strata, costs.account)
