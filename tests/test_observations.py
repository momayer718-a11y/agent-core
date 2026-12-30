"""A delayed delivery can name the wrong resource for as long as we observe."""

import copy
import unittest

from corework.observations import with_previous


class TimingTests(unittest.TestCase):
    def test_two_explanations_with_the_same_timeline(self):
        rows = [
            {
                "run": f"r{i}",
                "reads": list(("A", "B", "C", "D", "")[i % 5]),
                "changed": ["tray"] if i % 5 == 1 else [],
            }
            for i in range(100)
        ]
        original = copy.deepcopy(rows)
        reply = with_previous(rows)
        self.assertEqual(rows, original)
        self.assertEqual(reply["comparisons"], 99)
        self.assertEqual(reply["current"][0]["resource"], "B")
        self.assertEqual(reply["previous"][0]["resource"], "A")
        self.assertEqual(reply["current"][0]["support"], reply["previous"][0]["support"])
        self.assertIn(
            [{"lag": 0, "resource": "B"}, {"lag": 1, "resource": "A"}],
            reply["indistinguishable"],
        )
        self.assertTrue(reply["advisory"])

    def test_rejects_bad_endpoints_and_single_rows(self):
        row = {"run": "A", "reads": [], "changed": []}
        for sample in ([row], [], [row, row], [row, {}], [{}, row]):
            with self.subTest(sample=sample), self.assertRaises(ValueError):
                with_previous(sample)
