"""Tests for exact finite-state scheduling, including adversarial assumptions."""

import unittest
from dataclasses import replace
from itertools import product
from math import fsum

from frontiers.allocation.study import (
    PROBES,
    Costs,
    Model,
    Planner,
    evaluate,
    play,
    study,
)


class AllocationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.results = study()

    def test_prior_and_alignment_have_different_roles(self):
        prior = Model()
        worlds = list(prior.worlds())
        self.assertEqual(len(worlds), 128)
        self.assertAlmostEqual(fsum(w for _, _, w in worlds), 1)
        self.assertAlmostEqual(fsum(w for y, _, w in worlds if y), prior.bad)
        agent = Planner(prior)
        for key in ("stamp", "observed", "policy"):
            for x in (0, 1):
                self.assertAlmostEqual(agent.recommend({key: x}, 0)["p_bad"], prior.bad)
        self.assertEqual(agent.recommend({}, 3, 3)["next"], "stamp")
        self.assertEqual(agent.recommend({"stamp": 0}, 2)["next"], "report")
        self.assertEqual(agent.recommend({"stamp": 1}, 2)["next"], "policy")

    def test_budget_and_permission_constraints(self):
        p = Planner()
        self.assertIsNone(p.recommend({}, 0)["next"])
        self.assertIsNone(p.recommend({}, 3, 3, allowed=())["next"])
        self.assertIsNone(p.recommend({}, 3, 3, allowed=("stamp",))["next"])
        self.assertEqual(p.recommend({}, 3, 3, allowed=("review",))["next"], "review")
        for bad in ({"bogus": 0}, {"report": True}, {"stamp": 2}):
            with self.assertRaises(ValueError):
                p.recommend(bad, 1)
        with self.assertRaises(ValueError):
            p.recommend({}, -1)
        for readings in product((0, 1), repeat=6):
            for cap in range(7):
                path, _ = play(p, readings, cap, cap)
                self.assertEqual(len(set(path)), len(path))
                self.assertLessEqual(len(path), cap)
                self.assertTrue(set(path) <= set(PROBES))

    def test_bellman_matches_realized_paths(self):
        for model, costs in [
            (Model(), Costs()),
            (Model(shared=0.35, bad=0.63), Costs(miss=2, probe=0.15)),
        ]:
            p = Planner(model, costs)
            previous = float("inf")
            for cap in range(7):
                answer = p.recommend({}, cap, cap)
                actual = evaluate(p, model, cap, cap)["loss"]
                self.assertAlmostEqual(answer["risk"] - answer["gain"], actual)
                self.assertLessEqual(actual, previous)
                self.assertLessEqual(
                    actual, evaluate(p, model, cap, fixed=p.best_subset(cap))["loss"]
                )
                previous = actual

    def test_static_optimum_by_exhaustive_external_scoring(self):
        # Separate oracle: aggregate actual label loss after a fixed portfolio.
        from itertools import combinations

        p = Planner()
        all_losses = [
            evaluate(p, p.model, 3, fixed=chosen)["loss"]
            for k in range(4)
            for chosen in combinations(PROBES, k)
        ]
        self.assertAlmostEqual(
            min(all_losses), self.results["budget"]["3"]["best_static"]["loss"]
        )

    def test_context_can_be_useful_without_a_vote(self):
        rows = self.results["budget"]["3"]
        self.assertLess(rows["three"]["loss"], rows["best_static"]["loss"])
        self.assertGreater(rows["three"]["miss"], rows["best_static"]["miss"])
        self.assertLess(rows["best_static"]["loss"], rows["two"]["loss"])
        self.assertGreater(rows["ignore_correlation"]["loss"], rows["three"]["loss"])
        self.assertLess(rows["ignore_correlation"]["defer"], rows["three"]["defer"])

    def test_drift_and_conservative_bounds(self):
        stress = self.results["drift"]
        self.assertGreater(stress["trust_old"]["loss"], 1.0)
        self.assertLess(stress["robust_on_drift"]["loss"], 1.0)
        self.assertGreater(
            stress["robust_on_nominal"]["loss"],
            self.results["budget"]["3"]["optimal"]["loss"],
        )
        nominal = Model()
        drift = replace(nominal, pair_quality=0.57)
        p = Planner(nominal, alternatives=(drift,))
        for cap in range(5):
            selection = p.recommend({}, cap, cap)
            for world in (nominal, drift):
                self.assertLessEqual(
                    evaluate(p, world, cap, cap)["loss"],
                    selection["risk"] - selection["gain"] + 1e-7,
                )

    def test_extreme_limits(self):
        self.assertIsNone(Planner(costs=Costs(probe=1.1)).recommend({}, 6, 6)["next"])
        for name in ("clear", "block"):
            self.assertNotEqual(
                Planner(error_limit=0).recommend(
                    {"policy": 1, "observed": 0, "stamp": 1}, 0
                )["stop"],
                name,
            )
        self.assertEqual(self.results["error_limits"]["0.0"]["defer"], 1)
        self.assertGreater(self.results["error_limits"]["0.01"]["defer"], 0.5)
        with self.assertRaises(ValueError):
            Model(shared=1.0)
        with self.assertRaises(ValueError):
            Costs(probe=-1)
