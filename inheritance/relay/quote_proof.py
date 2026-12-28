"""Independent check of a price-question policy given its quoted possibilities."""

from dataclasses import replace
from itertools import combinations

from . import schedule_truth


def validate(goal, offers):
    if (
        type(offers) is not tuple
        or not 1 <= len(offers) <= 24
        or len(goal.items) > 6
        or len(goal.venues) > 4
        or any(
            type(q) is not tuple
            or len(q) != len(goal.items)
            or any(type(x) is not int or x < 1 for x in q)
            for q in offers
        )
    ):
        raise ValueError("outside finite quote experiment")


def layers(table):
    """Construct every observable cell, then mark those solvable in <= t questions."""
    prices = list(table)
    columns = range(len(prices[0]))
    root = frozenset(prices)
    cells = {root}
    for j in columns:
        for block in tuple(cells):
            cells.update(
                frozenset(q for q in block if q[j] == x) for x in {q[j] for q in block}
            )
    solved = {s for s in cells if len({table[q] for q in s}) == 1}
    turns = 0
    while root not in solved:
        saved = set()
        for s in cells - solved:
            for j in columns:
                if all(
                    frozenset(q for q in s if q[j] == x) in solved
                    for x in {q[j] for q in s}
                ):
                    saved.add(s)
                    break
        if not saved:
            raise ValueError("inconsistent labels")
        solved.update(saved)
        turns += 1
    return turns


def fixed_width(table):
    """Fewest fixed columns distinguishing all different first actions."""
    pairs = [(x, y) for x, y in combinations(table, 2) if table[x] != table[y]]
    n = len(next(iter(table)))
    for size in range(n + 1):
        for chosen in combinations(range(n), size):
            if all(any(x[j] != y[j] for j in chosen) for x, y in pairs):
                return size
    raise AssertionError("full rows should suffice")


def check_tree(items, table, proposed):
    """No query once resolved. All reachable answers, and only those, must occur."""
    if (
        type(proposed) is not dict
        or set(proposed) != {"worst", "tree"}
        or type(proposed["worst"]) is not int
    ):
        return False

    def walk(block, node):
        if type(node) is not dict:
            return None
        labels = {table[r] for r in block}
        if len(labels) == 1:
            return 0 if node == {"cancel": list(next(iter(labels)))} else None
        if set(node) != {"ask", "branches"} or node["ask"] not in items:
            return None
        index = items.index(node["ask"])
        groups = {}
        for row in block:
            groups.setdefault(str(row[index]), []).append(row)
        if (
            len(groups) < 2
            or type(node["branches"]) is not dict
            or groups.keys() != node["branches"].keys()
        ):
            return None
        depths = [walk(group, node["branches"][name]) for name, group in groups.items()]
        return None if None in depths else 1 + max(depths)

    return walk(tuple(table), proposed["tree"]) == proposed["worst"] == layers(table)


def labels(world, offers):
    validate(world.goal, offers)
    table = {}
    for prices in dict.fromkeys(offers):
        scene = replace(world, goal=replace(world.goal, values=prices))
        steps = schedule_truth.score(scene)["steps"]
        if not steps:
            raise ValueError("initial threshold unreachable")
        table[prices] = tuple(steps[0]["cancel"])
    return table


def judge(goal, offers, rows, answer):
    validate(goal, offers)
    table = {}
    for prices in dict.fromkeys(offers):
        endpoints = schedule_truth.bounds(replace(goal, values=prices), rows)
        if endpoints is None:
            return "inconsistent"
        lo, hi = endpoints
        if lo != hi:
            return "unknown"
        if not lo["steps"]:
            return "unsupported"
        table[prices] = tuple(lo["steps"][0]["cancel"])
    return "proved" if check_tree(goal.items, table, answer) else "wrong"
