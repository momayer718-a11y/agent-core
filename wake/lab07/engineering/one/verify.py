"""Read-only verification. Run python3 -B verify.py in this directory."""

import doctest
from itertools import combinations, permutations
import json
from pathlib import Path
import unittest

import audit
import continuity
import test_continuity


def subsets(values):
    for count in range(len(values) + 1):
        yield from combinations(values, count)


def recount(n):
    """Independently count the negative control, including multi-item leaks.

    Construct DAGs from all linear orders, deduplicate, then compute reusable
    sets by fixed point. Collapse the six non-verified states into one class
    and use their multiplicities to recover exact counts.
    """
    vertices = range(n)
    graphs = set()
    for order in permutations(vertices):
        for edges in subsets(tuple(combinations(order, 2))):
            graphs.add(tuple(frozenset(u for u, v in edges if v == i) for i in vertices))

    total = affected = next_items = review_items = reusable_items = 0
    for parents in graphs:
        for nonverified in subsets(vertices):
            bad = set(nonverified)
            direct = {i for i in vertices if parents[i].isdisjoint(bad)}
            reused = set()
            while True:
                eligible = {i for i in vertices if parents[i] <= reused}
                if eligible - bad == reused:
                    break
                reused = eligible - bad
            exposed = direct - eligible
            a = len(exposed - bad)
            b = len(exposed & bad)
            weight = 6 ** len(bad)
            total += weight
            # An exposed verified row always leaks. Of the other six states,
            # three still stay held, two move to next, and one moves to review.
            safe = 0 if a else 3 ** b * 6 ** (len(bad) - b)
            affected += weight - safe
            reusable_items += a * weight
            next_items += 2 * b * weight // 6
            review_items += b * weight // 6

    return dict(nodes=n, dags=len(graphs), cyclic_graphs_rejected=2 ** (n * (n - 1)) - len(graphs),
                checked=total, shallow_unsafe_snapshots=affected,
                shallow_false_releases=dict(next=next_items, review=review_items, reusable=reusable_items))


def main():
    suite = unittest.defaultTestLoader.loadTestsFromModule(test_continuity)
    result = unittest.TextTestRunner(verbosity=1).run(suite)
    if not result.wasSuccessful() or result.testsRun < 12 or result.skipped:
        raise SystemExit("incomplete unit checks")
    example = doctest.testmod(continuity)
    if example.failed or example.attempted < 2:
        raise SystemExit("example check failed")

    stored = Path(__file__).with_name("evidence.json").read_bytes()
    if audit.evidence().encode("utf-8") != stored:
        raise SystemExit("exhaustive replay differs from recorded evidence")
    data = json.loads(stored)
    census = [recount(n) for n in range(1, 5)]
    if census != data["census"] or data["smallest_shallow_failure"] != 3:
        raise SystemExit("independent count or minimal counterexample mismatch")

    print("OK", sum(r["checked"] for r in census), "valid snapshots,",
          sum(r["cyclic_graphs_rejected"] for r in census), "cycles rejected")
    print("Direct-only control:", sum(r["shallow_unsafe_snapshots"] for r in census),
          "unsafe snapshots,", sum(sum(r["shallow_false_releases"].values()) for r in census),
          "falsely released items")
    print("OK paired plans, chain", data["chain"]["length"], "and width", data["wide"]["width"])


if __name__ == "__main__":
    main()
