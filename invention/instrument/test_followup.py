import math
import sys
import unittest
from fractions import Fraction
from unittest.mock import patch

from . import followup as f
from .study import label


class RepairTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        f.train.cache_clear()
        with patch.object(f, "unseen", side_effect=AssertionError("audit leaked")):
            cls.obj = f.discover()
        cls.result = f.study()

    def test_development_and_transfer_are_disjoint(self):
        _, development, cutoff = f.development()
        self.assertEqual((cutoff, len(development)), (699, 715))
        unseen = {xy for group in f.unseen().values() for xy in group}
        self.assertEqual(len(unseen), 768)
        self.assertFalse(unseen.intersection(development))

    def test_runtime_does_not_call_a_teacher(self):
        with (
            patch.object(f, "train", side_effect=AssertionError("retraining")),
            patch.object(f, "feedback", side_effect=AssertionError("teacher")),
        ):
            for x, y in [
                (sys.float_info.max, 0.375),
                (sys.float_info.max, sys.float_info.max),
                (math.ulp(0.0), 0.0),
                (-3.0, -4.0),
                (0.0, 0.0),
            ]:
                self.assertTrue(f.exact(f.instrument(x, y), f.measure(self.obj, x, y)))
            self.assertIsNone(f.measure(self.obj, math.inf, 0.0))
            self.assertIsNone(f.measure(self.obj, 0.0, math.nan))

    def test_source_and_primitive_ablations(self):
        runs = self.result["runs"]
        for name in ("no_new_reading", "whole", "last_only"):
            self.assertIsNone(runs[name]["program"])
        self.assertEqual(sum(runs["mixed"]["prior_passed"].values()), 448)
        self.assertEqual(sum(runs["no_endpoints"]["prior_passed"].values()), 448)
        self.assertEqual(runs["no_endpoints"]["blind_passed"]["radius_overflow"], 4)
        self.assertEqual(runs["mixed"]["blind_passed"]["radius_overflow"], 96)
        self.assertEqual((runs["mixed"]["gained"], runs["mixed"]["lost"]), (197, 0))

    def test_real_overflow_is_distinct_from_rounding_overflow(self):
        m = Fraction(sys.float_info.max)
        b = m + Fraction(math.ulp(sys.float_info.max)) / 2
        failures = [
            (x, y)
            for x, y in f.unseen()["rounding_boundary"]
            if f.measure(self.obj, x, y) is None
        ]
        self.assertEqual(len(failures), 34)
        for x, y in failures:
            self.assertLess(m * (m + 2 * Fraction(x)), Fraction(y) ** 2)
            self.assertLess(Fraction(y) ** 2, b * (b + 2 * Fraction(x)))
            self.assertTrue(f.nearest(f.instrument(x, y), sys.float_info.max))

    def test_precision_regressions_and_rational_checker(self):
        strict = self.result["posthoc_nearest"]
        self.assertEqual(
            (strict["before"], strict["after"], sum(strict["lost"].values())),
            (480, 638, 15),
        )
        for group in f.unseen().values():
            for x, y in group:
                row = f.instrument(x, y)
                self.assertTrue(f.nearest(row, label(row)))


if __name__ == "__main__":
    unittest.main()
