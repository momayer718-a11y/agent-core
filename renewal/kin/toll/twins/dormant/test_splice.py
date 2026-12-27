import unittest
from . import world as w,splice as s
from .test_dormant import replay_fixture


class TestSplice(unittest.TestCase):
    def test_cannot_detach_distinct_parents(self):
        h=replay_fixture(lambda g,b,t:w.start(b,t[1]))
        with self.assertRaises(ValueError):
            s.path(h,1,'F',13,True)
        q=s.prove(h,13)
        self.assertEqual((q['merges'],q['matchings'],q['positions']),(0,1,0))
        self.assertEqual(q['totals']['W']['joint']['fixed'],56)

    def test_empty_suffix_does_not_inflate_count(self):
        h=replay_fixture(lambda g,b,t:None if g==4 else w.start(b,t[1]))
        r=s.prove(h,4)
        self.assertEqual((r['merges'],r['movable'],r['matchings']),(28,0,1))
        d=s.prove(h,5)
        self.assertEqual((d['merges'],d['movable'],d['matchings']),(28,28,2**28))
        self.assertEqual(d['positions'],56)
        self.assertEqual(d['totals']['']['joint']['exchanged'],0)

    def test_crossing_both_prices_and_probes(self):
        h=replay_fixture(lambda g,b,t:None if g==1 else w.start(b,t[1]))
        d=s.prove(h,13)
        self.assertEqual(d['positions'],(11+4)*56)
        self.assertEqual(d['actions'],2*d['positions'])
        self.assertEqual(d['matchings'],2**28)
        for mode in 'WENZ':
            q=d['totals'][mode]['exact_joint']
            self.assertEqual((q['original'],q['exchanged'],q['lower'],q['upper']),(56,0,0,56))
            self.assertEqual(sum(q['hist'].values()),2**28)
            self.assertEqual(q['hist']['2'],28)
        h[w.key(7,5,'FY')]['tests'][0]['score']-=1
        with self.assertRaises(ValueError):
            s.prove(h,13)

    def test_unchanged_label_independent_actions(self):
        h=replay_fixture(lambda g,b,t:w.start(b,'X'))
        d=s.prove(h,13)
        self.assertEqual(d['matchings'],2**28)
        self.assertEqual(d['totals']['E']['code']['hist'],{'28':2**28})


if __name__=='__main__':
    unittest.main()
