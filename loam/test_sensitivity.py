import unittest
from . import sensitivity as r,book,traces


class Robustness(unittest.TestCase):
    def test_no_leakage_between_subsets(self):
        h={}
        for k,c in book.CASES.items():
            e='x<5' if c['seed']<4 else 'x==1 or y==4'
            h[k]=book.derive(k,{'seq':len(h)+1,'see':1,'reject':int(k=='01-D1'),'end':e,'try':[]},h)
        tech={'02-S1','03-R1','04-D2'}
        groups=r.samples(h,tech)
        self.assertEqual([len(v) for _,v in groups],[32,16,16,28,28,32,30,29,29,31,30])
        self.assertTrue(set(groups[6][1])-{0,1,2,3})
        self.assertIn(2,groups[6][1])
        self.assertNotIn(2,groups[8][1])
        self.assertEqual(set(groups[-2][1]), set(range(32))-{8})
        self.assertEqual(set(groups[-1][1]), set(range(32))-{8,31})
        self.assertEqual(r.HALVES[0],traces.LEFT)
        self.assertIn('去掉任意一个种子',r.summary(h,tech))
        self.assertIn('无定义',r.contrast(traces.features(h),'P',1,'same',()))
