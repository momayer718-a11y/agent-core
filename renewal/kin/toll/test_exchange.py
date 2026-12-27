"""Check anonymous answer exchanges independently and keep unlike inputs apart."""
from collections import Counter
from itertools import permutations
from math import factorial
import unittest
from . import exchange as e, world as w, renaming as rn
from .test_children import examples


class AnswerSwap(unittest.TestCase):
    def test_matching(self):
        for goals,choices in [((1,2,None),(None,2,1)),((1,2,3,3),(1,1,1,None)),
                              ((1,)*3+(2,)*3,(1,)*3+(2,)*3),((4,)*7,(2,)*7)]:
            brute=Counter(sum(q is not None and q==t for q,t in zip(goals,p)) for p in permutations(choices))
            self.assertEqual(brute,e.assignments(goals,choices))
        self.assertEqual(e.assignments(('A',)*3+('B',)*3,('A',)*6),{3:720})
        self.assertEqual(e.assignments((None,None,None),(None,None,None)),{0:6})

    def test_separate(self):
        flat=[('01','x',1,2),('02','x',1,1),('03','y',2,1),('04','y',2,2)]
        self.assertEqual(e.calc(flat)['distribution'],{2:4})
        free=[(x,'a',t,z) for x,_,t,z in flat]
        a=e.calc(free)
        self.assertEqual((a['lo'],a['hi']),(0,4))
        self.assertEqual(a['observed'],2)
        self.assertEqual(sum(a['distribution'].values()),factorial(4))
        a,b=examples()
        self.assertTrue(e.files(a,b))
        v=e.gather(a,b)['groups']
        self.assertEqual(v['previous']['n'],252)
        self.assertEqual(v['calibration']['n'],90)
        self.assertEqual(v['calibration']['has_goal'],54)

    def test_renaming(self):
        allv=rn.gather()
        self.assertEqual(allv['actual'],7)
        self.assertEqual(rn.extensions(()),factorial(10))
        self.assertEqual(rn.extensions(((1,2),(2,1))),0)
        for b in w.SEEDS:
            a=rn.pair(b)
            self.assertEqual(sum(a['counts']),factorial(10))
            self.assertEqual(a['counts'][1]+2*a['counts'][2],factorial(10)//3)
        self.assertEqual(rn.pair(2)['counts'][2],0)
        self.assertEqual(rn.pair(9)['counts'][2],155040)
