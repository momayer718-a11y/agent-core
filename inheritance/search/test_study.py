import json
import subprocess
import sys
import unittest
from pathlib import Path

from .machine import PROBES, Plan, construct, execute, infer, synthesize
from .study import (
    FINAL,
    HOLDOUT,
    VIEWS,
    A,
    B,
    C,
    ambiguity,
    check,
    examples,
    frontier,
    run,
    summary,
    truth,
)


class LampTests(unittest.TestCase):
    def test_observations_and_independent_geometry(self):
        self.assertEqual(len({infer(examples(v)) for v in VIEWS}), 48)
        self.assertEqual((len(FINAL), len(HOLDOUT)), (44, 253))
        self.assertFalse(set(PROBES) & set(HOLDOUT))
        for view in VIEWS:
            outputs = examples(view)
            self.assertEqual(tuple(truth(view, mask) for mask in PROBES), outputs)
            for plan in (construct(infer(outputs)), frontier()[view]):
                check(view, plan.moves)

    def test_flat_handoff_and_single_goal_replay(self):
        chain = run()
        for name, old, new in (
            ("A", frontier()[A], B),
            ("B", chain[B], C),
            ("C", chain[C], "Xyz"),
        ):
            self.assertIn(name, chain[new].source)
            goal = infer(examples(new))
            for alias in (name, "T"):
                plan = synthesize({goal}, old.save(alias))[goal]
                self.assertEqual(plan.moves, chain[new].moves)
                self.assertEqual(plan.trials, chain[new].trials)
                self.assertEqual(set(plan.moves) - set("lrs"), set())
        with self.assertRaises(ValueError):
            check(C, chain[B].moves)

    def test_fresh_interpreter_per_generation(self):
        text = ""
        expected = {A: frontier()[A], **run()}
        for name, view in zip("ABCD", (A, B, C, "Xyz"), strict=True):
            output = subprocess.check_output(
                [sys.executable, "-B", "-m", "inheritance.search.machine"],
                input=json.dumps([examples(view), text]),
                text=True,
                cwd=Path(__file__).resolve().parents[2],
            )
            plan = Plan(**json.loads(output))
            check(view, plan.moves)
            self.assertEqual(plan, expected[view])
            text = plan.save(name)

    def test_counterfactual_changes_with_horizon(self):
        with_a = run(limit=1024)
        without_a = run(keep_a=False, limit=1024)
        self.assertTrue({B, C} <= set(with_a))
        self.assertFalse({B, C} & set(without_a))
        self.assertEqual(summary(with_a)["D_solved"], 5)
        self.assertEqual(summary(without_a)["D_solved"], 2)
        a, b = run(limit=8192), run(False, 8192)
        self.assertEqual(set(a).intersection(FINAL), set(b).intersection(FINAL))
        self.assertEqual(
            summary(a)["D_total_search_edges"], summary(b)["D_total_search_edges"]
        )
        self.assertEqual(
            (summary(a)["D_total_moves"], summary(b)["D_total_moves"]), (1048, 292)
        )
        self.assertLess(
            summary(run(limit=65536))["D_solved"],
            sum(frontier()[v].trials <= 65536 for v in FINAL),
        )

    def test_same_reachability_different_execution(self):
        fresh = summary(frontier())
        inherited = summary(run())
        rebuilt = summary(run(answers=True))
        replanned = summary(run(keep_a=False))
        for result in (fresh, inherited, rebuilt, replanned):
            self.assertEqual(result["D_holdout_correct"], 44 * 253)
        self.assertLess(
            inherited["D_total_search_edges"], fresh["D_total_search_edges"]
        )
        self.assertGreater(inherited["D_total_moves"], fresh["D_total_moves"])
        for result in (rebuilt, replanned):
            self.assertEqual(
                result["D_total_search_edges"], inherited["D_total_search_edges"]
            )
            self.assertNotEqual(result["D_total_moves"], inherited["D_total_moves"])

    def test_insufficient_evidence_and_invalid_code(self):
        self.assertEqual(
            ambiguity()["different_outputs_on_frame_1"], {"xyz": 1, "Xyz": 2}
        )
        for values in (PROBES[1:], (0, 0, 0)):
            with self.assertRaises(ValueError):
                infer(values)
        with self.assertRaises(ValueError):
            execute("A", 1)
        with self.assertRaises(ValueError):
            synthesize(set(), "Z=As")
