"""Hand-calculated timing and intervention checks outside both sample grids."""

from dataclasses import replace
import unittest

from panels import replay
from press import Pair, simulate, visible
from rule import decide


EXAMPLE = Pair("small", 17, 4, 2, 1, 1, 0, 0, 9, 0)


class PressChecks(unittest.TestCase):
    def test_local_visibility_at_boundary(self):
        prior = [(2, 1, 4, 6, 9)]
        self.assertEqual(visible(prior, 3), ((1, 1, None, None, None),))
        self.assertEqual(visible(prior, 4), ((2, 1, 2, None, None),))
        self.assertEqual(visible(prior, 8), ((6, 1, 2, None, None),))
        self.assertEqual(visible(prior, 9), ((7, 1, 2, 4, 7),))

    def test_first_response_teaches_both_drives_differently(self):
        actual = simulate(EXAMPLE, 0, decide)
        self.assertEqual(actual.a[:4], ((4, 0, 4, 5, 5), (21, 0, 21, 24, 24),
                                       (38, 1, 39, 42, 42), (55, 1, 56, 57, 57)))
        self.assertTrue(all(item[1] == 0 for item in actual.b))
        self.assertEqual(actual.hits[:4], (1, 1, 0, 0))

    def test_difference_appears_after_an_empty_interval(self):
        x, y = (simulate(EXAMPLE, j, decide) for j in (0, 1))
        self.assertEqual(x.a[:10], y.a[:10])
        self.assertEqual(x.a[9], (156, 1, 157, 158, 158))
        self.assertEqual(x.a[10], (174, 1, 175, 178, 178))
        self.assertEqual(y.a[10], (174, 1, 175, 176, 176))
        self.assertLess(max(x.a[9][3], x.b[9][3]), x.b[10][0])
        self.assertEqual((x.a[11][1], y.a[11][1]), (1, 0))

    def test_one_tick_less_hides_the_impact(self):
        x, y = replay(replace(EXAMPLE, tail=0), decide)
        self.assertEqual(x["keep"].a, y["keep"].a)
        self.assertEqual(x["usual"].a[11][1], 0)
        self.assertEqual(x["usual"].a[12][1], 0)
        self.assertEqual(x["usual"].a[13][1], 1)
        self.assertNotEqual(x["usual"].b[10][3]-x["usual"].b[10][2],
                            y["usual"].b[10][3]-y["usual"].b[10][2])

    def test_load_absorbs_an_early_arrival(self):
        for shifted in (0, 1):
            r = simulate(replace(EXAMPLE, load=1), shifted, decide)
            self.assertEqual(r.a[9], (156, 1, 158, 159, 159))
            self.assertEqual(r.hits[9], 0)
            self.assertTrue(all(t[1] for t in r.a[4:]))

    def test_separate_a_notice_from_a_physical_change(self):
        stay, away = replay(EXAMPLE, decide)
        self.assertEqual(stay["message"].a[10], stay["usual"].a[10])
        self.assertEqual(stay["body"].a[10], away["usual"].a[10])
        self.assertEqual(stay["message"].a[11][1], 0)
        self.assertEqual(away["hide"].a[11][1], 1)
        self.assertEqual(stay["other"].a, stay["usual"].a)

    def test_long_notice_delays_switch(self):
        r = simulate(replace(EXAMPLE, lag=18), 1, decide)
        self.assertEqual(r.a[10][-1], 194)
        self.assertEqual(r.a[11][:2], (191, 1))
        self.assertEqual(r.a[12][:2], (208, 0))


if __name__ == "__main__":
    unittest.main()
