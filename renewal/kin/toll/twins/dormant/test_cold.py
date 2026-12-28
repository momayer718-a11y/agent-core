import unittest
from . import cold, timing, world as w
from .test_dormant import replay_fixture


class TestRolling(unittest.TestCase):
    def test_all_empty_following_occupation(self):
        h=replay_fixture(lambda g,b,t:None if g==2 else w.start(b,t[1]))
        d=cold.compute(h,3)
        self.assertEqual(list(d['four_blank'].values()),[[2]]*14)
        for a in 'FP':
            r=d[a]
            self.assertEqual(r['totals']['passed_on'],28)
            self.assertEqual(r['totals']['later_vanished'],28)
            self.assertEqual(r['totals']['new'],28)
            self.assertEqual(r['paths']['ever_reborn'],28)
            self.assertEqual(r['paths']['never_empty'],0)

    def test_separate_not_together(self):
        h=replay_fixture(lambda g,b,t:w.start(b,t[1]) if (g%2==0)==(t[1]=='X') else None)
        d=cold.compute(h,12)
        for a in 'FP':
            self.assertEqual(d[a]['pair_status']['exact_ever'],14)
            self.assertEqual(d[a]['pair_status']['exact_simultaneous'],0)
            self.assertEqual(d[a]['pair_status']['ever_both_blank'],0)
        self.assertEqual(sum(map(len,d['four_blank'].values())),0)

    def test_clock_tolerance(self):
        self.assertIsNone(timing.elapsed(2,5,4000))
        self.assertIsNone(timing.elapsed(2,5,2000))
        self.assertEqual(timing.elapsed(2,5,1999),1001)
        self.assertEqual(timing.elapsed(2,5,4001),-1001)
        with self.assertRaises(ValueError):
            timing.elapsed(4,2,20)

    def test_stable_cash_flow(self):
        h=replay_fixture(lambda g,b,t:w.start(b,t[1]))
        d=cold.compute(h,12)
        for a in 'FP':
            s=d[a]['totals']
            self.assertEqual((s['later_copies'],s['copied'],s['new']),(308,336,0))
        self.assertEqual(d['P']['totals']['paid'],336)
        self.assertEqual(d['F']['totals']['paid'],0)


if __name__=='__main__':
    unittest.main()
