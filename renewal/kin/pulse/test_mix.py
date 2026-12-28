"""Verify upper envelopes against direct recomputation including every boundary."""
from fractions import Fraction as Q
from itertools import permutations,product
import unittest

from . import bounds, mix, optimum as opt, world as w


def contains(x,limits):
    for a,b,left,right in limits:
        if (Q(a)<x or Q(a)==x and left) and (Q(b)>x or Q(b)==x and right):
            return True
    return False


class Intervals(unittest.TestCase):
    def test_independent_recheck(self):
        for tag,doc in mix.compute().items():
            p=w.pairing(int(tag))['raw']
            a,b=p['A'],p['B']
            expected=[opt.free(t)['forms'] for t in (a,b)]
            def centered(t,x):
                times=sum(map(sum,t))
                return [[v*times*x.numerator+sum(row)*sum(col)*(x.denominator-x.numerator)
                         for v,col in zip(row,zip(*t))] for row in t]
            points=set(Q(i,100) for i in range(101))
            for row in doc['rows']:
                aa,bb=Q(row['start']),Q(row['end'])
                points.update([aa,bb,(aa+bb)/2])
            for x in sorted(points):
                targets=[opt.free(centered(t,x))['forms'] for t in (a,b)]
                matches=[row for row in doc['rows'] if (Q(row['start'])==x==Q(row['end']) or
                                                       Q(row['start'])<x<Q(row['end']))]
                self.assertEqual(len(matches),1)
                calc=[[opt.label(y) for y in u] for u in targets]
                self.assertEqual(matches[0]['forms'],calc)
                self.assertEqual(contains(x,doc['split']),set(targets[0]).isdisjoint(targets[1]))
                votes=[[opt.dist(shape,expected[i])<opt.dist(shape,expected[1-i])
                        for shape in targets[i]] for i in [0,1]]
                self.assertEqual(contains(x,doc['both']),all(map(all,votes)))
                self.assertEqual(contains(x,doc['possible']),all(map(any,votes)))

    def test_secondary_range(self):
        a=[[4,2,4],[1,3,3],[4,3,3]]
        b=[[-3,2,1],[0,3,-1],[1,1,0]]
        for m in 'FC':
            rows=product(range(3),repeat=3) if m=='F' else permutations(range(3))
            pairs=[(opt.cross(a,q),opt.cross(b,q)) for q in rows]
            top=max(x for x,y in pairs)
            bonuses=[y for x,y in pairs if x==top]
            self.assertEqual(bounds.extrema(m,a,b),(top,len(bonuses),min(bonuses),max(bonuses)))
