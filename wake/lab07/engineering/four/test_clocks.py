"""Small constructed counterfactuals before the full development grid."""

import unittest

from experiment import experiment
from observer import Observer, predictions
from plant import Plant, calibrate, deliver, effect
from score import clocks, lead


class BoundaryTests(unittest.TestCase):
    def test_joint_and_individual_are_different(self):
        self.assertEqual(effect(2, 2, 3, 2, 2), (0, 1))
        self.assertEqual(effect(2, 2, 6, 2, 2), (1, 1))
        self.assertEqual(effect(2, 6, 2, 2, 2), (2, 1))
        self.assertEqual(effect(2, 6, 6, 2, 2), (3, 1))
        self.assertEqual(effect(3, 5, 5, 2, 2), (3, 1))
        self.assertEqual(effect(4, 2, 2, 2, 2), (0, 0))

    def test_analytic_choices_match_clones(self):
        for a in range(2, 9):
            for b in range(2, 9):
                for g, code in enumerate(predictions(a, b, 2)):
                    self.assertEqual(code % 4, effect(g, a, b, 2, 2)[0])
                    self.assertEqual(code >= 4, deliver(g, a, b, 2) > 5)

    def test_strict_cutoff(self):
        obs = Observer(calibrate("queue", ("u", "v")))
        with self.assertRaises(ValueError):
            obs.issue(4, [[0, "take", 2, 4, None]])
        with self.assertRaises(ValueError):
            obs.issue(4, [[0, "take", 3, 2, None]])

    def test_one_order_not_enough(self):
        obs = Observer(calibrate("queue", ("u", "v")))
        obs.jobs = {0: 0, 1: 0}
        obs.narrow(0, [3, 5, 3])
        self.assertEqual(obs.allowed, 5)
        obs.narrow(1, [4, 3, 3])
        self.assertEqual(obs.allowed, 4)
        obs.narrow(1, [4, 3, 4])
        self.assertEqual(obs.allowed, 0)

    def test_missing_response_does_not_rule_out(self):
        obs = Observer(calibrate("heat", ("u", "v")))
        rows = [[0, "job", 0, 0, 0], [0, "load", 1, 1, [2, 0]],
                [0, "u", 2, 2, None], [0, "v", 3, 3, None]]
        record = obs.issue(4, rows)
        self.assertEqual(record[:3], [31, 1, 0])
        self.assertEqual(record[7:9], [-1, -1])

    def test_strict_triple_time_and_recovery(self):
        rows = [[0, 0, 0, 4, 2, 2, 2, 0, 1], [1, 0, 0, 7, 4, 4, 8, 2, 1],
                [0, 0, 0, 5, 5, 5, 13, 0, 1], [1, 0, 0, 6, 6, 6, 18, 3, 1]]
        self.assertEqual(clocks(rows, [1, 1], 2), [4, 2, 2, 3, 1, 2, 4, 3])
        guesses = [[-1, 7], [3, 7], [3, 3], [0, 7]]
        self.assertEqual(lead(rows, guesses, 0, 4), 3)
        self.assertIsNone(lead(rows, guesses, 0, 2))

    def test_blind_process_records_before_disclosure(self):
        plants = [Plant("queue", g, 0, [(2, 1), (5, 0)]) for g in range(5)]
        summary, batches = experiment("queue", plants, length=5)
        self.assertEqual(summary["groups"]["all"]["runs"], 5)
        batch = batches[0]
        first = [r[3][0][9] for r in batch["tracks"]]
        self.assertEqual(first, [0] * 5)
        self.assertEqual(batch["codes"][0], [31, 0, 0, -1, -1, 0, 0] + [-1] * 6)


if __name__ == "__main__":
    unittest.main()
