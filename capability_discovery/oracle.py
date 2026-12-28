"""Reference observations and an independent threshold game for query fees."""

import json
from collections import Counter
from dataclasses import replace
from functools import lru_cache
from itertools import combinations, product
from pathlib import Path
from random import Random

from inheritance.relay import audit

from .gateway import parse, rows


def example():
    task = (Path(__file__).parent / "tasks" / "fee.md").read_text(encoding="utf-8")
    return json.loads(task.split("```json")[1].split("```")[0])


@lru_cache(maxsize=16000)
def first(scene):
    # Tree search over feasible lineup chains, independent of the deployed solver.
    _, _, _, _, cases = audit.shape(scene)
    plan = audit.search(scene, cases, Counter())
    if not plan["steps"]:
        raise ValueError("infeasible first step")
    return tuple(plan["steps"][0]["cancel"])


def labels(job):
    scene, offers = parse(job)
    return {
        p: first(replace(scene, goal=replace(scene.goal, values=p)))
        for p in dict.fromkeys(offers)
    }


def minimum(table, fees):
    """Smallest budget at which every answer can be guaranteed.

    Enumerate all observable cells. Mark monochromatic cells first and admit
    larger cells when *all* children of a question fit the remaining budget.
    No access to the proposed decision or a library method.
    """
    root = frozenset(table)
    cells = {root}
    for j in range(len(fees)):
        for cell in tuple(cells):
            cells.update(
                frozenset(r for r in cell if r[j] == x) for x in {r[j] for r in cell}
            )
    ready = {c: 0 for c in cells if len({table[r] for r in c}) == 1}
    if root in ready:
        return 0
    paths = {}
    for c in cells - ready.keys():
        paths[c] = [
            (
                fee,
                tuple(frozenset(r for r in c if r[j] == x) for x in {r[j] for r in c}),
            )
            for j, fee in enumerate(fees)
            if len({r[j] for r in c}) > 1
        ]
    costs = {0}
    for price in fees:
        costs.update(x + price for x in tuple(costs))
    for b in sorted(costs):
        for cell, choices in paths.items():
            if cell in ready:
                continue
            for cost, groups in choices:
                if all(child in ready and ready[child] + cost <= b for child in groups):
                    ready[cell] = b
                    break
        if root in ready:
            return b
    raise AssertionError("full quote distinguishes every decision")


def measure(items, table, fees, tree):
    """Reject missing and extraneous answers, even if the nominal cost looks right."""

    def walk(block, node):
        if type(node) is not dict:
            raise ValueError("node")
        outcomes = {table[r] for r in block}
        if len(outcomes) == 1:
            if node != {"cancel": list(next(iter(outcomes)))}:
                raise ValueError("wrong stop")
            return 0
        if set(node) != {"ask", "branches"} or node["ask"] not in items:
            raise ValueError("missing question")
        j = items.index(node["ask"])
        groups = {}
        for r in block:
            groups.setdefault(str(r[j]), []).append(r)
        if (
            type(node["branches"]) is not dict
            or len(groups) < 2
            or groups.keys() != node["branches"].keys()
        ):
            raise ValueError("branch")
        return fees[j] + max(
            walk(group, node["branches"][key]) for key, group in groups.items()
        )

    return walk(list(table), tree)


def check(job, answer, *, table=None):
    if (
        type(answer) is not dict
        or set(answer) != {"worst", "tree"}
        or type(answer["worst"]) is not int
    ):
        return False
    if table is None:
        table = labels(job)
    fees = rows(job, "fees")
    try:
        value = measure(job["items"], table, fees, answer["tree"])
    except ValueError:
        return False
    return value == answer["worst"] == minimum(table, fees)


def cohort(n=180, seed=20261222):
    """Include ties, duplicated quotes and correlated rows. Keep trivial cases."""
    rng = Random(seed)
    for index in range(n):
        while True:
            width = rng.randint(2, 6)
            names = rng.sample(["X", "A", "d", "L", "二", "🎻", "a", "é", "é"], width)
            sites = [
                [
                    rng.sample(names, rng.randint(1, width))
                    for _ in range(rng.randint(0, 4))
                ]
                for _ in range(rng.randint(1, 4))
            ]
            locked = [x for x in names if rng.random() < 0.15]
            start = rng.randint(1, len(sites))
            if sum(not any(set(e) <= set(locked) for e in s) for s in sites) >= start:
                break
        offers = [
            [rng.choice([1, 2, 3, 7, 11]) for _ in names]
            for _ in range(rng.randint(2, 12))
        ]
        if index % 5 == 0:
            offers.append(list(offers[0]))
        fees = [1 if index % 9 == 0 else rng.randint(1, 12) for _ in names]
        yield {
            "items": names,
            "sites": sites,
            "locked": locked,
            "start": start,
            "offers": offers,
            "fees": fees,
        }


def prices():
    for fees in product((1, 3, 9), repeat=4):
        yield {**example(), "fees": list(fees)}


def enumerate_fixed(table, fees):
    """Best nonadaptive choice, used as a separate check."""
    best = sum(fees)
    for n in range(len(fees) + 1):
        for cols in combinations(range(len(fees)), n):
            seen = {}
            if all(
                seen.setdefault(tuple(row[j] for j in cols), t) == t
                for row, t in table.items()
            ):
                best = min(best, sum(fees[j] for j in cols))
    return best
