"""Small regression checks on named contrasts from the frozen grid."""

import unittest

from limit_check import Case, charges, consequence, receipt, signature, stop_times, unpack
from reference import clocks, delivered, original
from rules import cautious, relaxed


WARM = Case(16, 28, 4, 7, 2, 6, 0, "heat", 1, 2, 0)


def self_rows(k):
    return clocks(k, original(k))[k.seat]


class LimitTests(unittest.TestCase):
    def test_same_ordinary_history_opposite_consequences(self):
        other = WARM._replace(offset=0, plant="light")
        rows = self_rows(WARM)
        self.assertEqual(rows[6], [194, 4, 198, 201, 201])
        self.assertEqual(self_rows(other), rows)
        self.assertEqual(consequence(WARM), ("safe", [4, 1]))
        self.assertEqual(consequence(other), ("protect", [-3, -7]))
        for k in (WARM, other):
            view = delivered(self_rows(k), 7)
            self.assertEqual([cautious(4, view), relaxed(4, view)], [4, 0])

    def test_free_in_one_place_but_paired_place_pays(self):
        k = WARM._replace(plant="light", x=4)
        twin = k._replace(offset=0)
        self.assertEqual(charges(k, 0), (8, 4))
        self.assertEqual(charges(k, 4), (7, 4))
        self.assertEqual(charges(twin, 4), (14, 11))
        self.assertEqual(stop_times(k)[1], 7)
        self.assertIsNone(stop_times(twin)[1])

    def test_same_tick_receipt_only_on_one_side(self):
        k = WARM._replace(lag=24, x=3)
        twin = k._replace(offset=0)
        self.assertEqual((receipt(k), receipt(twin)), (8, 7))
        self.assertEqual(unpack(signature(k, 7))[1][6], [31, 4, 4, None, None])
        self.assertEqual(unpack(signature(twin, 7))[1][6], [31, 4, 4, 7, 31])
        self.assertEqual([stop_times(k)[1], stop_times(twin)[1]], [8, None])
        for which in (k, twin):
            for q in (7, 8):
                self.assertEqual(unpack(signature(which, q))[1], delivered(self_rows(which), q))

    def test_time_to_notice_is_not_time_to_act_correctly(self):
        k = WARM._replace(lag=24, x=3, p=14)
        twin = k._replace(offset=0)
        self.assertNotEqual(signature(k, 15), signature(twin, 15))
        self.assertEqual(stop_times(k), [15, None, None])
        self.assertEqual(stop_times(twin), [15, None, None])

    def test_no_evidence_or_no_following_job(self):
        for k in (WARM._replace(x=0), WARM._replace(p=15)):
            self.assertEqual(stop_times(k), [None, None, None])

    def test_hidden_peer_loss_even_with_known_plant(self):
        far, near = WARM._replace(offset=-3), WARM._replace(offset=5)
        self.assertEqual(self_rows(far), self_rows(near))
        self.assertEqual(consequence(far), ("safe", [4, 0]))
        self.assertEqual(consequence(near), ("transfer", [4, -1]))
        for mask in (65532, 124):
            self.assertEqual(clocks(far, (mask, 0))[0], clocks(near, (mask, 0))[0])


if __name__ == "__main__":
    unittest.main()
