"""Local histories only. These examples have no evaluation calendars."""

import unittest

from contrast import contrast
from carry import carry
from station import clear


class ContrastTests(unittest.TestCase):
    def test_retain_residue(self):
        past = ((1, 0, 6), (18, 0, 24), (35, 1, 41))
        self.assertEqual(clear(5)(52, past), 1)
        self.assertEqual(carry(5)(52, past), 0)

    def test_first_and_constant(self):
        for mode in (False, True):
            observe = contrast(mode)
            self.assertEqual(observe(6, ()), 0)
            self.assertEqual(observe(40, ((6, 0, 11), (23, 0, 28))), 0)

    def test_only_local_gap_breaks_the_tie(self):
        past = ((6, 0, 8), (23, 0, 28))
        self.assertEqual(contrast(False)(40, past), 0)
        self.assertEqual(contrast(True)(40, past), 1)
        self.assertEqual(contrast(True)(41, past), 0)

    def test_keep_only_strict_dominance(self):
        past = ((6, 0, 12), (23, 0, 28))
        for mode in (False, True):
            observe = contrast(mode)
            self.assertEqual(observe(40, past), 1)
            self.assertEqual(observe(57, past + ((40, 1, 43),)), 1)
            self.assertEqual(observe(57, past + ((40, 1, 45),)), 0)
            self.assertEqual(observe(74, past + ((40, 1, 45), (57, 0, 64))), 0)

    def test_three_tick_bound(self):
        for mode in (False, True):
            self.assertEqual(contrast(mode)(40, ((6, 0, 13), (23, 0, 26))), 0)


if __name__ == "__main__":
    unittest.main()
