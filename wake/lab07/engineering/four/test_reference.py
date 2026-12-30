"""Boundary and reconstruction checks for the independent scorer."""

from copy import deepcopy
import unittest

from reference import effects, from_prefix, grids, residuals


class ReferenceTests(unittest.TestCase):
    def test_closed_forms_for_residuals(self):
        jobs = [int(i % 5 in (1, 2, 4)) for i in range(120)]
        work = [(i * 3 % 7, i * 5 % 4) for i in range(len(jobs))]
        for engine in ("queue", "heat"):
            prior = [0, 0]
            for i, pair in enumerate(residuals(engine, jobs, work)):
                self.assertEqual(pair, tuple(prior))
                for side, extra in enumerate(work[i]):
                    if engine == "queue":
                        prior[side] = max(prior[side] + 2 * jobs[i] + extra - 2, 0)
                    else:
                        prior[side] = (prior[side] + jobs[i] + extra) // 2

    def test_on_time_threshold(self):
        self.assertEqual(effects([5, 6, 5, 6, 2]), [1, 6, 1, 6, 0])
        self.assertEqual(effects([6, 5, 5, 6, 2]), [5, 2, 2, 5, 0])

    def test_prefix_invariance_until_the_actual_cutoff(self):
        grid = next(g for g in grids() if g.name == "second_queue")
        rows = [[0, 0, 0, 2, 5, 2, 4, 1, 1], [0, 0, 0, 2, 2, 2, 6, 0, 1],
                [0, 0, 0, 2, 2, 2, 10, 0, 1]]
        alternate = deepcopy(rows)
        alternate[0][5:7] = [5, 5]
        z = [(0, 3), (0, 0), (0, 0)]
        left, right = (list(from_prefix(grid, r, z)) for r in (rows, alternate))
        self.assertEqual(left[:2], right[:2])
        self.assertNotEqual(left[2], right[2])

    def test_unobserved_mask_and_score_cannot_change_advice(self):
        grid = next(g for g in grids() if g.name == "qextra")
        rows = [[1, 0, 0, 4, 4, 4, 4, 1, 1] for _ in range(5)]
        for i, row in enumerate(rows):
            row[6] += 4 * i
        clone = [r[:7] + [0, 0] for r in rows]
        z = [(0, 0)] * len(rows)
        self.assertEqual(list(from_prefix(grid, rows, z)), list(from_prefix(grid, clone, z)))


if __name__ == "__main__":
    unittest.main()
