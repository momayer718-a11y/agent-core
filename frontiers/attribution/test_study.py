import unittest
from fractions import Fraction
from itertools import combinations, permutations

from .matrix import ALL, EDGES, ROUTES, best, compare
from .study import (
    Receipt,
    audit,
    copies,
    optimum,
    resolved,
    shares,
    twins,
    verdict,
    worlds,
)


class AttributionTests(unittest.TestCase):
    def test_attempt_integrity_and_negative_test(self):
        failed = Receipt("b", 3, ("test1", 0))
        spec = Receipt("a", 2, ("spec1", 1))
        invalid = Receipt("c", 1, None)
        echo = Receipt("d", 1, ("spec1", 1))
        report = audit((failed, failed, spec, invalid, echo), resolved)
        self.assertEqual(report["units"], 7)
        self.assertEqual(report["attempts"], 4)
        self.assertEqual(report["sources"]["test1"]["shapley"], Fraction(1, 2))
        self.assertEqual(report["sources"]["spec1"]["shapley"], Fraction(1, 2))
        self.assertEqual(verdict({"test1": 0, "spec1": 1}), "counterexample")
        self.assertEqual(verdict({"test1": 0, "spec0": 1}), "unknown")
        self.assertEqual(verdict({"test1": None, "spec1": 1}), "unknown")
        self.assertEqual(verdict({"test1": 0, "spec1": None}), "unknown")
        self.assertEqual(
            verdict({"test1": 0, "spec1": 1, "spec0": 0, "test0": 0}), "unknown"
        )
        for bad in (
            Receipt("a", 1, ("spec1", 1)),
            Receipt("b", 2, ("spec1", 0)),
            Receipt("c", -1, None),
            Receipt("d", True, None),
        ):
            with self.assertRaises(ValueError):
                audit((spec, bad), resolved)

    def test_shares_match_permutation_enumeration(self):
        items = (("a", 1), ("b", 1), ("c", 1), ("d", 1))

        def value(d):
            return 1 + int("a" in d and "b" in d) - int("c" in d)

        expected = {k: 0 for k, _ in items}
        for order in permutations(items):
            seen = {}
            for k, v in order:
                prior = value(seen)
                seen[k] = v
                expected[k] += Fraction(value(seen) - prior, 24)
        got = shares(items, value)
        self.assertEqual([r["shapley"] for r in got], list(expected.values()))
        self.assertEqual(sum(expected.values()), value(dict(items)) - value({}))
        with self.assertRaises(ValueError):
            shares(items * 4, value)

    def test_copy_effects(self):
        for n in range(1, 10):
            for either in (True, False):
                r = copies(n, either)
                self.assertEqual(r["a_raw"], Fraction(n if either else 1, n + 1))
                self.assertEqual(r["a_grouped"], Fraction(1, 2))
                self.assertEqual(r["units"], n + 1)

    def test_unobserved_routes(self):
        result = twins()
        self.assertTrue(result["identical_logs"])
        for name in ("portable", "single"):
            self.assertEqual(result[name]["routed_zero_route_credit"], 128)
            self.assertEqual(result[name]["routed_counterexamples"], 64)
            self.assertEqual(result[name]["best_adaptive"], 128)
        self.assertEqual(result["single"]["best_fixed"], 32)
        self.assertEqual(result["single"]["no_route"], {2: 32, 3: 64, 4: 96, 5: 128})
        self.assertEqual(result["portable"]["no_route"][3], 128)
        with self.assertRaises(ValueError):
            optimum(worlds(4, False), -1)

    def test_independent_coverage_check(self):
        cases = (0, 1, 209, 3333, ALL)
        for mask in range(ALL + 1):

            def valid(route, test, mask=mask):
                return route == test or bool(mask & EDGES[route, test])

            exact = max(
                sum(valid(r, a) or valid(r, b) for r in ROUTES)
                for a, b in combinations(ROUTES, 2)
            )
            self.assertEqual(best(mask), exact)
            if mask in cases:
                inputs = worlds(4, True)
                for row, _ in inputs:
                    for i in ROUTES:
                        if not valid(row["route"], i):
                            row[f"test{i}"] = None
                self.assertEqual(optimum(inputs, 3, routing=False), exact * 32)

    def test_all_off_route_matrices(self):
        data = compare()
        self.assertEqual(data["matrices"], 4096)
        self.assertEqual(data["best_fixed"]["interventions"], 19212)
        self.assertEqual(data["target"]["interventions"], 16728)
        self.assertEqual(data["target"]["single"], 12)
        self.assertEqual(data["target"]["portable"], 2)
        self.assertEqual(data["target_vs_best_fixed"]["more"], 1503)
