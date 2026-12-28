"""Forward cross-check using two hands of five, with no inverse matching lookup."""
from collections import Counter
from fractions import Fraction
from itertools import combinations,product
import unittest

from . import habits

DIGITS='0123456789'


def hand(s):
    for single in s:
        first,*other=[x for x in s if x!=single]
        for partner in other:
            yield single,first+partner,''.join(x for x in other if x!=partner)


def other(s):
    return ''.join(x for x in DIGITS if x not in s)


def canonical(word):
    return min(''.join(sorted(word)),other(word))


def run():
    lefts=['0'+''.join(g) for g in combinations(DIGITS[1:],4)]
    tables={k:{s:Counter() for s in lefts} for k in ('five','early','lone')}
    for s in lefts:
        for (a,i,j),(b,k,m) in product(hand(s),hand(other(s))):
            text=''.join(sorted([i,j,k,m]))
            start=text[:4]
            tables['lone'][s][canonical(start+min(a,b))]+=1
            tables['early'][s][canonical(start+other(start)[0])]+=1
            tables['five'][s][canonical(text[:5])]+=1
    return tables


class Repeated(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tables=run()

    def test_witness_and_scores(self):
        self.assertEqual(self.tables,habits.matrices())
        self.assertEqual(self.tables['lone']['01234'],{'01234':225})
        for k,t in self.tables.items():
            self.assertTrue(all(sum(r.values())==225 for r in t.values()))
        self.assertTrue(all(r[s]==0 for s,r in self.tables['five'].items()))
        for src,dst in [('01234','01235'),('01235','01234')]:
            self.assertEqual(self.tables['five'][src][dst],36)
        for src,links,dst in [('01234',['01','23','56','78'],'01235'),
                              ('01235',['01','23','46','78'],'01234')]:
            self.assertTrue(all((u in src)==(v in src) for u,v in links))
            self.assertEqual(''.join(links)[:5],dst)
            self.assertEqual(sum((u in dst)==(v in dst) for u,v in links),3)

    def test_paths(self):
        m=self.tables['five']
        expect=habits.powers(m)
        # Boolean composition versus path multiplicities.
        masks={s:sum(1<<i for i,u in enumerate(m) if u in m[s]) for s in m}
        reach=masks.copy()
        for i,r in enumerate(expect):
            self.assertEqual(sum(bits.bit_count() for bits in reach.values()),r['positive'])
            self.assertEqual(sum((mask>>j)&1 for j,mask in enumerate(reach.values())),r['self_cases'])
            prev=reach
            reach={}
            for s in m:
                reach[s]=0
                for v in m[s]:
                    reach[s]|=prev[v]
        self.assertEqual([r['positive'] for r in expect],[6950,15165,15858,15876])
        self.assertTrue(all(q==(1<<126)-1 for q in reach.values()))
        # Four-step counts for two extrema, factored independently through a midpoint.
        for which in ('min','max'):
            count,x,y=expect[3][which]
            observed=sum(sum(m[x][a]*m[a][v] for a in m[x])*
                         sum(m[v][b]*m[b][y] for b in m[v]) for v in m)
            self.assertEqual(count,observed)

    def test_fresh_names(self):
        # Average fixed names over all relabelled sources. Equal orbit sizes
        # assign equal mass to each individual target at the same distance.
        for key,table in self.tables.items():
            counts=Counter()
            for src,row in table.items():
                for end,n in row.items():
                    moved=len(set(src)-set(end))
                    counts[min(moved,5-moved)]+=n
            per=[Fraction(counts[i],126*225*c) for i,c in enumerate((1,25,100))]
            data=habits.fresh()[key]
            self.assertEqual(list(map(str,per)),data['each'])
            self.assertEqual(str(sum(q*q*n for q,n in zip(per,(1,25,100),strict=True))),data['after_two'])
        self.assertTrue(habits.files())
