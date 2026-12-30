"""Short checks of recurrence and omission without opening the shift grid."""

import unittest

from periodic import Periodic
from plant import calibrate
from shifts import Shifts


class PeriodicTests(unittest.TestCase):
    def test_repeated_position_and_type_required(self):
        model = Periodic(calibrate("queue", ("a", "b")))
        model.allowed = 0
        model.jobs = {0: 0, 12: 1, 24: 0}
        model.learn(0, 3)
        self.assertEqual(model.forecast(12, 0), (-1, 0, -1))
        self.assertEqual(model.forecast(12, 1), (-1, -1, -1))
        model.learn(12, 55)
        self.assertTrue(model.periodic)
        model.learn(24, 98)
        self.assertFalse(model.periodic)
        self.assertEqual(model.forecast(36, 0), (-1, -1, -1))

    def test_period_competes_with_local_connection(self):
        model = Periodic(calibrate("heat", ("a", "b")))
        model.allowed = 2
        model.jobs = {0: 0, 12: 0}
        model.learn(0, 2)
        self.assertEqual(model.forecast(12, 0), (2, -1, -1))
        model.learn(12, 51)
        self.assertEqual(model.forecast(24, 0), (2, 2, -1))

    def test_no_hard_reset_at_boundaries(self):
        for mode in ("extra", "short"):
            world = Shifts("queue", 0, [(6, 3)] * 4, 0, 0, False, mode)
            work = [world.advance(i) for i in range(13)]
            self.assertGreater(work[12][3], 4)
            self.assertEqual(work[12][1:3], [7, 3])
            self.assertEqual(world.shared(12), (6, 3))

    def test_stations_receive_different_extras(self):
        world = Shifts("heat", 2, [(1, 3)] * 4, 1, 1, True, "extra")
        self.assertEqual(world.demand(12), [1, 4])
        self.assertEqual(world.demand(13), [2, 3])
        self.assertEqual(world.demand(24), [1, 6])
        self.assertEqual(world.demand(26), [4, 3])


if __name__ == "__main__":
    unittest.main()
