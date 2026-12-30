"""Counterexamples and shape checks for local evidence pairs."""

import copy
import itertools
import unittest

from corework.witness import compare


class PairTests(unittest.TestCase):
    def setUp(self):
        self.history = [
            {"run": "r1", "inputs": {"x": "0", "y": "0"}, "output": "0"},
            {"run": "r2", "inputs": {"x": "0", "y": "1"}, "output": "1"},
            {"run": "r3", "inputs": {"x": "1", "y": "0"}, "output": "0"},
        ]

    def test_order_and_content(self):
        original = copy.deepcopy(self.history)
        for rows in itertools.permutations(self.history):
            result = compare(list(rows))
            self.assertEqual(set(result["pairs"]["y"]), {"r1", "r2"})
            self.assertEqual(result["unresolved"], ["x"])
            self.assertEqual(result["contradictions"], [])
        self.assertEqual(original, self.history)

    def test_inconsistency_withdraws_all_suggestions(self):
        other = dict(self.history[1], run="r4", output="0")
        result = compare(self.history + [other])
        self.assertEqual(result["pairs"], {})
        self.assertEqual(result["contradictions"], [["r2", "r4"]])
        self.assertEqual(result["unresolved"], ["x", "y"])

    def test_joint_change_does_not_identify_either(self):
        result = compare(self.history[1:])
        self.assertEqual(result["pairs"], {})
        self.assertEqual(result["unresolved"], ["x", "y"])

    def test_duplicate_observation_and_opaque_values(self):
        rows = [dict(row, output="a" * 64) for row in self.history]
        result = compare(rows + [dict(rows[0], run="r4")])
        self.assertEqual(result["distinct_inputs"], 3)
        self.assertEqual(result["pairs"], {})

    def test_invalid_history(self):
        row = self.history[0]
        for case in (
            None,
            [],
            [1],
            [row, row],
            [{}],
            [dict(row, extra=1)],
            [dict(row, inputs={})],
            [dict(row, output=False)],
            [row, dict(row, run="two", inputs={"x": "0"})],
        ):
            with self.subTest(case=case), self.assertRaises(ValueError):
                compare(case)


if __name__ == "__main__":
    unittest.main()
