"""Independent exact search for a temporary all-stations objective."""

from itertools import product

from rehearsal.intake import STATIONS

from .oracle import best, evaluate
from .orders import build


def covers(doc, plan):
    return {doc["orders"][key]["site"] for key in plan} == set(STATIONS)


def fair(doc):
    """Match only disjoint links. Enumerate each block, bound by resource prices."""
    evaluate(doc, {})
    ids = doc["orders"]
    cap = tuple(doc["stock"].values())
    matched = [k for a, b, _ in doc.get("links", ()) for k in (a, b)]
    if len(matched) != len(set(matched)):
        raise ValueError("requires disjoint links")
    blocks = [(a, b) for a, b, _ in doc.get("links", ())] + [
        (k,) for k in ids if k not in matched
    ]
    choices = []
    for block in blocks:
        menus = [[None, *ids[key]["modes"]] for key in block]
        group = []
        for row in product(*menus):
            part = {k: v for k, v in zip(block, row, strict=True) if v is not None}
            modes = [ids[k]["modes"][v]["use"] for k, v in part.items()]
            demand = tuple(sum(m.get(d, 0) for m in modes) for d in doc["stock"])
            if any(x > y for x, y in zip(demand, cap, strict=True)):
                continue
            mask = sum({1 << STATIONS.index(ids[k]["site"]) for k in part})
            group.append((evaluate(doc, part), mask, demand, part))
        choices.append(sorted(group, key=lambda opt: -opt[0]))
    choices.sort(key=lambda group: -group[0][0])
    limit = len(choices)
    possible = [0] * (limit + 1)
    # Relax individual shelf limits into a single pooled capacity.
    bounds = [[0] * (sum(cap) + 1) for _ in range(limit + 1)]
    for i in reversed(range(limit)):
        possible[i] = possible[i + 1]
        for score, mask, demand, _ in choices[i]:
            possible[i] |= mask
            need = sum(demand)
            for n in range(need, len(bounds[i])):
                bounds[i][n] = max(bounds[i][n], bounds[i + 1][n - need] + score)
    full = (1 << len(STATIONS)) - 1
    winner = None
    visited = {}

    def visit(i, left, gain, mask, plan):
        nonlocal winner
        if mask | possible[i] != full:
            return
        if winner and gain + bounds[i][sum(left)] <= winner[0]:
            return
        if i == limit:
            winner = (gain, plan)
            return
        prev = visited.get((i, left, mask))
        if prev is not None and prev >= gain:
            return
        visited[i, left, mask] = gain
        for value, seen, needed, selection in choices[i]:
            after = tuple(x - y for x, y in zip(left, needed, strict=True))
            if min(after) >= 0:
                visit(i + 1, after, gain + value, mask | seen, plan | selection)

    visit(0, cap, 0, 0, {})
    if winner and (not covers(doc, winner[1]) or evaluate(doc, winner[1]) != winner[0]):
        raise AssertionError("coverage solution")
    return winner


def separating(issue, carry):
    """Target a disagreement, never an observed agent outcome."""
    for seed in range(issue * 1000, issue * 1000 + 100):
        doc = build(seed, 16, carry, linked=True, version=issue)
        unconstrained = best(doc)
        if covers(doc, unconstrained[1]):
            continue
        covered = fair(doc)
        if covered and covered[0] < unconstrained[0]:
            return seed, unconstrained, covered
    raise ValueError("no separating problem found")
