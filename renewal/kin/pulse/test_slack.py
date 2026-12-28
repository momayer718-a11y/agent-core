"""Test exact score loss to a tie or reversal without using any settlement."""
from itertools import product
import unittest

from . import optimum as opt, slack as s


class Margin(unittest.TestCase):
    def test_gap(self):
        a=((6,6,2,1),(3,1,0,2),(6,5,7,5),(7,4,5,4))
        for b in (a,((4,1,0,2),)*4,((4,1,0,2),(1,4,0,2),(0,1,4,2),(0,1,2,4))):
            for left,right in ((a,b),(b,a)):
                u,v=[opt.free(x)['forms'] for x in (left,right)]
                bad=[]
                all_losses=[]
                top=opt.free(left)['top']
                for point in product(range(4),repeat=4):
                    loss=top-opt.cross(left,point)
                    all_losses.append(loss)
                    if s.margin(opt.form(point,4),u,v)<=0:
                        bad.append(loss)
                q=s.cheapest(left,u,v)
                self.assertEqual(q['loss'],min(bad))
                self.assertEqual(q['better'],sum(n<min(bad) for n in all_losses))

    def test_marginal_ties(self):
        table=[[3,1,0],[1,3,0],[0,0,1]]
        self.assertEqual(s.totals(table,'C'),[(0,1,2),(1,0,2)])
        self.assertEqual(len(s.totals(table,'F')),8)
        self.assertTrue(all(2 not in p for p in s.totals(table,'F')))
