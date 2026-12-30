"""Small read-only inspections of issued examples."""

import unittest

import review


class ReviewTests(unittest.TestCase):
    def test_known_before_and_external_afterward(self):
        result = review.inspect(8, 5)
        local = result["local"]
        self.assertEqual(set(local), {"gauges", "returned", "verdict", "chosen_wait"})
        self.assertEqual((local["returned"], local["chosen_wait"]), (5, 0))
        audit = result["audit"]
        self.assertEqual([r["job"] for r in audit["support"]], [2, 3, 4])
        saved = audit["saved_press_clamp_cart_chain"]
        self.assertEqual(saved["14"], [3, 0, -3, -3])
        self.assertEqual(saved["17"], [3, 0, 3, 3])

    def test_opposed_evidence_and_no_claim(self):
        a, b = review.inspect(8, 1), review.inspect(104, 1)
        self.assertEqual(a["local"], b["local"])
        self.assertEqual(a["local"]["verdict"], "empty")
        self.assertEqual(a["audit"]["support"], [])
        self.assertIsNone(a["audit"]["leaders"])

    def test_unknown_indices(self):
        for index, job in ((-1, 0), (1440, 2), (0, -1), (2, 65)):
            with self.assertRaises(ValueError):
                review.inspect(index, job)


if __name__ == "__main__":
    unittest.main()
