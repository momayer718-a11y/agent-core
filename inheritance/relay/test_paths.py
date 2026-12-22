import unittest
from collections import Counter
from itertools import product

from agent_core import dump

from . import audit, paths
from . import schedule_truth as check
from .worlds import Goal, World, families


class RetentionTests(unittest.TestCase):
    def test_same_answers_can_hide_old_evidence(self):
        pair = paths.pair_report(paths.same_answers())
        self.assertTrue(pair["same_answers"] and pair["different_decisions"])
        self.assertFalse(pair["same_observations"])
        self.assertEqual([x["base_proved"] for x in pair["scenes"]], [1, 1])

    def test_identical_tapes_require_a_new_observation(self):
        pair = paths.pair_report(paths.twins())
        self.assertTrue(pair["same_answers"] and pair["same_observations"])
        self.assertTrue(pair["different_decisions"])
        a, b = pair["scenes"]
        self.assertEqual(a["first_observations"], b["first_observations"])
        self.assertEqual(len(a["first_observations"]), 25)
        self.assertEqual(a["questions"][:3], b["questions"][:3])
        self.assertEqual(a["questions"][3]["keep"], ["A"])
        self.assertFalse(a["questions"][3]["cancel"])
        self.assertEqual(b["questions"][3]["cancel"], [("D",)])
        self.assertEqual([x["base_proved"] for x in (a, b)], [0, 0])
        self.assertEqual([x["schedule"]["peak_regret"] for x in (a, b)], [2, 1])
        for world in paths.twins():
            self.assertEqual(paths.investigate(world, "implication")["proved"], 1)

    def test_tie_order_and_truncation(self):
        r = paths.ties()
        self.assertEqual(r["all"], r["reverse"])
        self.assertEqual(r["first"]["verdict"], "wrong")
        self.assertEqual(r["first"]["plan"]["peak_regret"], 1)
        self.assertEqual(r["all"]["plan"]["peak_regret"], 0)

    def test_explicit_exception_vs_false_assumption(self):
        w = World(Goal(("A",), (1,), 0, ("E",), 1), ((1,),), (("E", 1),))
        self.assertEqual(audit.run(w, Counter())["expected"]["steps"][0]["loss"], 0)
        w = World(Goal(tuple("ABC"), (2, 3, 3), 0, ("E",), 1), ((1, 2),), (("E", 3),))
        x = audit.run(w, Counter(), allow_invalid=True)
        self.assertEqual(x["verdict"], "proved")
        self.assertEqual(x["got"]["steps"][0]["loss"], 5)
        self.assertEqual(x["expected"], x["scored"])
        self.assertEqual(x["expected"]["steps"][0]["loss"], 3)
        self.assertEqual(
            check.judge(w.goal, x["rows"], x["got"], monotone=False), "unsupported"
        )

    def test_all_completions_of_two_item_schedule(self):
        g = Goal(("X", "Y"), (1, 1), 0, ("east", "west"), 1)
        qs = list(product(g.venues, (1, 2, 3)))
        tables = []
        for edges in product(families(2), repeat=2):
            w = World(g, edges)
            tables.append(([w.read(v, [q])[0] for v, q in qs], dump(check.score(w))))
        for tape in product((True, False, None), repeat=len(qs)):
            rows = [
                (v, q, y) for (v, q), y in zip(qs, tape, strict=True) if y is not None
            ]
            options = {
                o
                for t, o in tables
                if all(y is None or y == x for y, x in zip(tape, t, strict=True))
            }
            result = check.bounds(g, rows)
            if not options:
                self.assertIsNone(result)
            else:
                low, high = result
                self.assertTrue({dump(low), dump(high)} <= options)
                self.assertEqual(low == high, len(options) == 1)
