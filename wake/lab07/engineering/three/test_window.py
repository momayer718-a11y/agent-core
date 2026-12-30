"""The time of a positive sighting matters."""

import unittest

from window import Window


class WindowTests(unittest.TestCase):
    def setUp(self):
        self.policy = Window([[0, 0, 1, 3], [0, 1, 1, 3], [1, 0, 1, 1], [1, 1, 1, 1],
                              [2, 0, 1, 2], [2, 1, 1, 2]])

    def view(self, events):
        state = self.policy.start
        for event in events:
            state = self.policy.observe(state, event)
        row = self.policy.notice(state)
        return dict(zip(self.policy.fields + self.policy.names, row, strict=True))

    def test_early_sighting_does_not_exonerate(self):
        row = self.view([(1, 0, 1, 1), (0, 0, 1, 6)])
        self.assertEqual(row["candidate"], 1)
        self.assertEqual(row["live"], 3)
        self.assertEqual(row["reopen"], 2)
        self.assertEqual(row["lifetime"], 0)

    def test_seen_after_switch(self):
        row = self.view([(0, 0, 1, 4), (2, 0, 1, 2)])
        self.assertEqual(row["candidate"], 3)
        self.assertEqual(row["common"], 7)
        self.assertEqual(row["live"], 3)
        self.assertEqual(row["reopen"], 2)

    def test_failure_does_not_provide_usage_evidence(self):
        row = self.view([(0, 0, 1, 4), (1, 1, 0, 0), (2, 1, None, 0)])
        self.assertEqual(row["reactive"], 2)
        self.assertEqual(row["served_since"], 1)
        self.assertEqual(row["reopen"], 6)


if __name__ == "__main__":
    unittest.main()
