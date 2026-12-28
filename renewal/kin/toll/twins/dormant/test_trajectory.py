import unittest
from . import baselines as b, trajectory as tr, world as w, metrics as m
from .test_dormant import replay_fixture
from .surface import dump


class TestTrajectory(unittest.TestCase):
    def test_frozen_predictions(self):
        result=b.generate()
        self.assertEqual((w.HERE/'baselines.json').read_text(),dump(result)+'\n')
        self.assertEqual((w.HERE/'BASELINES.md').read_text(),b.report(result))
        for row in result['wake'].values():
            self.assertEqual(len(row),7)
            self.assertEqual(row['NN']['options'],6)
            self.assertEqual(row['NN']['score'],28)

    def test_equal_best_incompatible_history(self):
        for policy,n in [('repeat',28),('first',0),('empty',0)]:
            h=replay_fixture(lambda g,bid,t:(b.cold(bid,t[0],t[1],policy)['edges'][g-1]
                                           if g<13 else None))
            d=tr.values(h,12)
            self.assertEqual(d['F']['summary']['functional'],n)
            self.assertEqual(d['F']['summary']['exact'],n)
            self.assertEqual(d['P']['summary']['any_wire'],0)
            self.assertEqual(d['F']['summary']['merged'],14-n//2)
            if policy=='first':
                self.assertEqual(d['F']['summary']['after_loss'],11)
                self.assertEqual(d['F']['summary']['same_wire'],5)

    def test_gap_and_resplit_counts(self):
        h=replay_fixture(lambda g,bid,t:(None if g in (2,3) else w.start(bid,t[1])))
        for g in range(1,13):
            d=tr.values(h,g)
            for a in 'FP':
                stats=d[a]['summary']
                self.assertEqual(stats['functional'],28*int(g==1))
                self.assertEqual(stats['after_merge'],28*int(g>=4))
                self.assertEqual(stats['revived'],28*int(g==4))
                self.assertEqual(stats['new'],28*int(g==4))
                self.assertEqual(stats['remade'],14*int(g>=4))
            self.assertEqual(tr.report(g,d).count('.md)'),58)

    def test_asymmetric_blank_retains_a_distinction(self):
        h=replay_fixture(lambda g,bid,t:(None if t[1]=='X' else w.start(bid,'Y')))
        for a,r in tr.values(h,12).items():
            stats=r['summary']
            self.assertEqual((stats['merged'],stats['functional'],stats['lost']),(0,14,14))
            self.assertTrue(all(m.pair(h,bid,a)['distinguishable'] for bid in w.SEEDS))


if __name__=='__main__':
    unittest.main()
