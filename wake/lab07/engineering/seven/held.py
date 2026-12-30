"""Held grid. The program and separate replay are fixed before generation."""

from itertools import product

from first import evaluate, save_once
from forks import forks
from rig import Rig, layout
from second import RULES
from spring import Linear, Spring
from third import COMPETITION


POLICIES = dict(keep=Spring, linear=Linear, **RULES, **COMPETITION)
ROUTES = tuple(range(12, 20))


def schedules():
    tapes = ("still", "count", "turn", "link", "stride", "reverse")
    for (i, j), sign, tape, w, k, lag in product(layout(5), (1, -1), tapes,
                                                 (6, 8), (2, 4), (0, 1)):
        yield Rig(5, i, j, sign, tape, w, k, 9, 4, 10, lag)


def fourth():
    data = evaluate("held", schedules(), ROUTES, 1440, POLICIES, store_base=True)
    data.update(forks("held", schedules(), ROUTES, 1440))
    return data


if __name__ == "__main__":
    save_once(fourth())
