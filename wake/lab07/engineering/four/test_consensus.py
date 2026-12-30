"""Agreement and timing tests using only small constructed observations."""

import unittest

from consensus import Consensus, shared
from observer import predictions
from plant import calibrate


class AgreementTests(unittest.TestCase):
    def test_only_one_late(self):
        self.assertEqual(shared(1 + 8, predictions(7, 3, 2)), 5)
        self.assertEqual(shared(1 + 8, predictions(7, 6, 2)), -1)
        self.assertEqual(shared(2 + 4, predictions(7, 3, 2)), 2)
        self.assertEqual(shared(2 + 4, predictions(3, 3, 2)), -1)

    def test_empty_or_conflicting(self):
        self.assertEqual(shared(0, [1, 1]), -1)
        self.assertEqual(shared(3, [0, 4]), -1)

    def test_external_can_precede_station_pair(self):
        model = Consensus(calibrate("queue", ("a", "b")))
        model.issue(0, [])
        model.issue(4, [[0, "job", 0, 0, 1], [0, "load", 1, 1, [1, 3]]])
        model.issue(8, [[1, "job", 4, 4, 0], [1, "load", 5, 5, [0, 0]], [1, "take", 7, 7, None]])
        self.assertEqual(model.allowed, 31)
        self.assertEqual(model.modeled, 5)
        model.issue(12, [[1, "a", 7, 8, None], [1, "b", 9, 9, None],
                         [2, "job", 8, 8, 1], [2, "load", 9, 9, [0, 0]]])
        self.assertEqual(model.allowed, 5)
        self.assertEqual(model.modeled, 5)

    def test_no_take_is_not_negative(self):
        model = Consensus(calibrate("heat", ("l", "r")))
        model.issue(0, [])
        model.issue(4, [[0, "job", 0, 0, 0], [0, "load", 1, 1, [4, 4]]])
        self.assertEqual(model.modeled, 31)


if __name__ == "__main__":
    unittest.main()
