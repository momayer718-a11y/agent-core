"""Check the audit from concrete occupied intervals, including the first discrepancy."""

import unittest

from reconstruct import census, geometry, independent, queue
from rail import unload


class CalendarTests(unittest.TestCase):
    def test_duration_starts_at_original_arrival(self):
        self.assertEqual(queue(8, 1), (14, 2, 6))
        self.assertEqual(queue(12, 1), (18, 2, 2))
        self.assertEqual(queue(6, 5), (13, 2, 5))
        self.assertEqual(queue(4, 5), (10, 7, 4))

    def test_first_case_and_unseen_last_return(self):
        c = next(census("dev"))[0]
        cut, parts = geometry(c)
        self.assertEqual((cut, len(parts)), (5, 8))
        live = independent(c, parts, "live")
        self.assertEqual(live[2].change, "h")
        self.assertEqual(live[2].old, (14, 2, 6))
        self.assertEqual(live[2].new, (18, 2, 2))
        self.assertEqual(live[3].change, "g")

    def test_equal_releases_and_both_work_arms(self):
        for phase in (1, 4, 5, 8):
            for first in (4, 6, 8, 10, 12):
                self.assertEqual(queue(first, phase), unload(first, phase))
        self.assertEqual(queue(4, 4), (10, 8, 4))
        self.assertEqual(queue(10, 1), (16, 2, 8))

    def test_wipe_timing_before_ridge(self):
        c = next(census("dev"))[0]
        _, parts = geometry(c)
        live = independent(c, parts, "live")
        early = independent(c, parts, "early")
        self.assertEqual((live[2].left, live[3].left, live[4].left), (0, 3, 0))
        self.assertEqual((early[2].left, early[3].left, early[4].left), (3, 0, 0))


if __name__ == "__main__":
    unittest.main()
