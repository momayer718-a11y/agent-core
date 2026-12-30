"""Synthetic three-stall market. Only the research programs import this file."""

from functools import cache
from itertools import permutations

from impact import impact

ALL = (1 << 9) - 1
LOTS = tuple(1 << i for i in range(9))
NAMES = {b: f"r{i // 3}{i % 3}" for i, b in enumerate(LOTS)}
ASSIGNMENTS = tuple(sum(1 << (3*i+j) for i, j in enumerate(p))
                    for p in permutations(range(3)))


def records(mask):
    return [NAMES[b] for b in LOTS if mask & b]


@cache
def offers(mask):
    """All feasible assignments in lexicographic supplier order."""
    return tuple(a for a in ASSIGNMENTS if a & mask == a)


def graph(watch):
    deps = {name: [] for name in NAMES.values()}
    deps["allocation"] = records(watch)
    deps["sign"] = ["allocation"]
    return deps


@cache
def triggered(watch, changed):
    answer = impact(graph(watch), records(changed))
    fired = "sign" in answer["affected"]
    if fired != bool(watch & changed):
        raise AssertionError("Unexpected dependency propagation")
    return fired


def text_rows(header, rows):
    return header + "\n" + "".join(",".join(map(str, row)) + "\n" for row in rows)
