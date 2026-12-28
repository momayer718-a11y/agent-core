"""Validate the transcript checker against a different possible-worlds calculation."""

import unittest
from itertools import product

from .evidence import Goal, infer, judge
from .worlds import World, example, families, truth


class CompletionTest(unittest.TestCase):
    def test_all_partial_tapes(self):
        # Two items at two venues give six nonempty probes, each ternary.
        # Compare against every compatible monotone pair of truth tables.
        probes = list(product(("a", "b"), (1, 2, 3)))
        for k, protected, prices in product((1, 2), range(4), ((1, 1), (3, 1))):
            goal = Goal(("x", "y"), prices, protected, ("a", "b"), k)
            owners = []
            for rules in product(families(2), repeat=2):
                world = World(goal, rules)
                answers = tuple(world.read(v, [mask])[0] for v, mask in probes)
                owners.append((answers, truth(world)))
            for tape in product((None, True, False), repeat=len(probes)):
                rows = [
                    (v, q, y)
                    for (v, q), y in zip(probes, tape, strict=True)
                    if y is not None
                ]
                possible = {
                    answer
                    for readings, answer in owners
                    if all(
                        a is None or a == b for a, b in zip(tape, readings, strict=True)
                    )
                }
                decision = infer(goal, rows)
                expected = (
                    "inconsistent"
                    if not possible
                    else "proved"
                    if len(possible) == 1
                    else "unknown"
                )
                self.assertEqual(decision.state, expected, (goal, tape))
                if len(possible) == 1:
                    self.assertEqual({decision.plans}, possible)

    def test_evidence_gaps_and_limits(self):
        g = example().goal
        self.assertEqual(judge(g, [], (2,)), "unknown")
        self.assertEqual(judge(g, [], (2,), monotone=False), "unsupported")
        self.assertEqual(
            judge(g, [("west", 1, True), ("west", 7, False)], (2,)), "inconsistent"
        )
        self.assertEqual(
            judge(g, [("west", 7, False), ("east", 7, False)], (2,)), "wrong"
        )
        wide = Goal(tuple(map(str, range(15))), (1,) * 15, 0, ("hall",), 1)
        self.assertEqual(judge(wide, [], (0,)), "limit")
        with self.assertRaises(ValueError):
            infer(g, [("east", 8, False)])
        with self.assertRaises(ValueError):
            g.normalize([("A",), ("A",)])
        with self.assertRaises(ValueError):
            Goal(("A",), (0,), 0, ("B",), 1)

    def test_empty(self):
        g = Goal((), (), 0, ("a", "b"), 1)
        self.assertEqual(infer(g, []).plans, (0,))
