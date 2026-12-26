"""Pure arithmetic boundary tests. No invented sessions or world states."""
from dataclasses import replace
import unittest
from . import criteria as c


class CriterionTests(unittest.TestCase):
    def test_balance_and_excluded_cue(self):
        self.assertEqual(c.score(c.LEFT), 6)
        self.assertEqual(c.score(c.RIGHT), -6)
        self.assertEqual(c.score(c.CUES), 0)
        self.assertEqual(c.score(c.HIDDEN), 0)
        self.assertEqual(c.score([]), 0)
        for v in ([78, 78], [100], [False], range(51)):
            with self.assertRaises(ValueError):
                c.score(v)
        with self.assertRaises(ValueError):
            c.Pair(5, 0)

    def test_two_opposite_sides_and_both_interruptions(self):
        pos, tie = c.Pair(2, -3), c.Pair(0, 0)
        ref = c.Readout(pos, pos, tie, tie, tie)
        self.assertTrue(ref.passes())
        for label in ('early2', 'early4', 'late4'):
            self.assertFalse(replace(ref, **{label: pos}).passes())
        for label in ('live2', 'live4'):
            for wrong in (c.Pair(6, 2), c.Pair(0, -3), c.Pair(-3, 2)):
                self.assertFalse(replace(ref, **{label: wrong}).passes())

    def test_decision_cannot_drop_a_block(self):
        pos, tie = c.Pair(2, -3), c.Pair(0, 0)
        good = c.Readout(pos, pos, tie, tie, tie)
        bad = replace(good, late4=pos)
        for k in (16, 17):
            values = dict(enumerate([good] * k + [bad] * (24-k), 1))
            self.assertEqual(c.decide(values), (k, k == 17))
            values.pop(24)
            with self.assertRaises(ValueError):
                c.decide(values)


if __name__ == '__main__':
    unittest.main()
