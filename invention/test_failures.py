from unittest import TestCase

from .methods import oak
from .stress import breached, disjoint
from .study import counterexample
from .trial import certificate_size, trial


class Failures(TestCase):
    def test_unsupported_proof_is_wrong(self):
        result = breached()
        self.assertEqual(result["minimal"], [1])
        self.assertFalse(result["trusted"]["exact"])
        self.assertEqual(result["trusted"]["status"], "verified")
        self.assertEqual(result["revoked"]["reason"], "no-monotonicity")

    def test_minimum_is_real(self):
        w = disjoint()
        self.assertEqual(certificate_size(2**26 - 1, w.truth), 8205)
        self.assertEqual(trial(w, oak.solve)["reason"], "limit")
        result = trial(w, oak.solve, limit=16384)
        self.assertEqual(result["status"], "verified")
        self.assertGreaterEqual(result["unique"], 8205)

    def test_critic_is_not_a_planner(self):
        result = counterexample()
        self.assertEqual(result["gap_only"]["reason"], "limit")
        self.assertEqual(result["oak"]["status"], "verified")
        self.assertEqual(result["oak"]["asked"], 7)
