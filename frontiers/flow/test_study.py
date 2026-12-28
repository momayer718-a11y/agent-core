import unittest
from random import Random

from .study import POLICIES, Job, Policy, generate, simulate, tree


class FlowTests(unittest.TestCase):
    def test_wait_release_does_not_erase_work(self):
        self.assertTrue(tree("pin")["blocked"])
        for d in range(8):
            turns = 8 * (3 * 2**d - 2)
            for order in ("fifo", "lifo"):
                trial = tree(order, depth=d)
                self.assertEqual((trial["finished"], trial["turns"]), (8, turns))
                self.assertFalse(trial["blocked"])
        self.assertLess(tree("lifo")["peak_waiting"], tree("fifo")["peak_waiting"])
        self.assertGreater(tree("lifo")["ticks"], tree("fifo")["ticks"])

    def test_lost_credit_guard(self):
        rng = Random(41)
        for _ in range(36):
            jobs = []
            for _i in range(13):
                width = rng.randint(1, 32)
                jobs.append(
                    Job(
                        rng.randrange(20),
                        width,
                        rng.randint(0, width),
                        rng.randrange(12),
                    )
                )
            policy = Policy(
                rng.randrange(1, 14),
                rng.randrange(4),
                rng.randrange(12),
                bool(rng.randrange(2)),
                bool(rng.randrange(2)),
            )
            result = simulate(jobs, policy, workers=4, horizon=10000)
            self.assertEqual(result["done"], len(jobs))
            self.assertLessEqual(result["peak"], policy.limit + policy.debt)
            self.assertLessEqual(result["avoidable"], result["discarded"])
            if policy.fence:
                self.assertEqual(result["avoidable"], 0)

    def test_admission_counterexample(self):
        jobs = generate("blocked")
        a, b = (simulate(jobs, POLICIES[k]) for k in ("fence", "borrow"))
        self.assertLess(b["p95"], a["p95"])
        self.assertGreater(b["peak"], a["peak"])
        jobs = generate("mostly_small")
        a, b = (
            simulate(jobs, Policy(limit, 2, 24, True, True), horizon=50)
            for limit in (8, 16)
        )
        self.assertGreater(b["done"], a["done"])
        self.assertGreater(b["p95"], a["p95"])

    def test_in_flight_cost(self):
        # The four children already in flight cannot be unissued.
        trial = simulate([Job(0, 9, 1)], Policy(1, 1, fence=True), workers=4)
        self.assertEqual((trial["discarded"], trial["avoidable"]), (3, 0))
        self.assertEqual(trial["ops"], 2 + 9 + 1 + 1 + 3)

    def test_single_worker(self):
        trial = simulate([Job(0, 3, 2)], Policy(1, fence=True), workers=1)
        self.assertEqual(trial["ticks"], 8)
        with self.assertRaises(ValueError):
            simulate([Job(0, 1)], Policy(1, 1), workers=1)

    def test_sparse_same(self):
        jobs = generate("sparse")
        ref = simulate(jobs, POLICIES["fifo"])
        for policy in POLICIES.values():
            self.assertEqual(simulate(jobs, policy), ref)
