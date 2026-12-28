import unittest
from itertools import product

from frontiers.coordination.study import accept, allocate, cost, fixture, study


class CoordinationTests(unittest.TestCase):
    def test_all_three_by_three(self):
        for bits in product((0, 1), repeat=9):
            rows = [
                {j: 1 + ((w + 1) * (j + 1)) % 7 for j in range(3) if bits[w * 3 + j]}
                for w in range(3)
            ]
            feasible = []
            for proposal in product(*[(-1, *row) for row in rows]):
                assigned = [j for j in proposal if j != -1]
                if len(set(assigned)) != len(assigned):
                    continue
                feasible.append(
                    (
                        -len(assigned),
                        sum(rows[w][j] for w, j in enumerate(proposal) if j != -1),
                    )
                )
            oracle = min(feasible)
            for m in ("cut", "full", "priced"):
                plan = allocate(rows, m)
                self.assertEqual(-plan.covered, oracle[0])
                self.assertLessEqual(plan.offers, sum(map(len, rows)))
                if m == "full" or (m == "priced" and plan.covered == 3):
                    self.assertEqual(cost(rows, plan), oracle[1])

    def test_starvation_and_price(self):
        rows = [{1: 1, 0: 2}, {2: 1, 0: 1000}, {2: 1, 1: 2}]
        self.assertEqual(cost(rows, allocate(rows, "cut")), 1002)
        self.assertEqual(cost(rows, allocate(rows, "priced")), 5)

    def test_binding_and_revocation(self):
        rows = fixture("stable", 1)
        a = allocate(rows, "priced")
        proofs = [(1, w, j) for w, j in enumerate(a.jobs)]
        self.assertTrue(accept(rows, a, 1, proofs))
        self.assertFalse(accept(rows, a, 2, proofs))
        self.assertFalse(accept(rows, a, 1, list(reversed(proofs))))
        self.assertFalse(accept(rows, a, 1, proofs[:-1]))
        del rows[0][a.jobs[0]]
        self.assertFalse(accept(rows, a, 1, proofs))

    def test_scenarios(self):
        outcomes = study(samples=24)
        self.assertEqual(outcomes["gap"]["priced"]["complete"], 0)
        self.assertGreater(
            outcomes["crowd"]["cut"]["rounds"], outcomes["crowd"]["full"]["rounds"]
        )
        self.assertLess(
            outcomes["shift"]["priced"]["offers"], outcomes["shift"]["full"]["offers"]
        )
        self.assertGreater(
            outcomes["shift"]["priced"]["queries"], outcomes["shift"]["full"]["queries"]
        )

    def test_invalid_inputs(self):
        for rows in ([], [{1: 2}], [{0: -1}]):
            with self.assertRaises(ValueError):
                allocate(rows, "cut")
