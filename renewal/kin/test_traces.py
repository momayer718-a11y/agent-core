"""Check logic of anonymous evidence, typed equality, open intervals and the joint bounds."""
from fractions import Fraction as F
from itertools import product
import unittest

from . import footprints as fp, graphs as g, omit, oracle as o, price, ranks as r, wide


class Traces(unittest.TestCase):
    def test_bits_and_strictness(self):
        for i,j in product(range(33),repeat=2):
            self.assertEqual(r.lower(r.value(i),r.value(j)),r.ALL if i<j else 0)
            self.assertEqual(r.equal(r.value(i),r.value(j)),r.ALL if i==j else 0)

    def test_independent_scores(self):
        empty=[set()]
        self.assertFalse(r.increasing(empty))
        self.assertFalse(r.matches(empty))
        for sets in product([{1},{2},{3,4},{1,2,3},{2,3,4}],repeat=4):
            self.assertEqual(r.matches(sets),any(len(set(k))==4 for k in product(*sets)))
            self.assertEqual(r.increasing(sets),any(list(k)==sorted(set(k)) for k in product(*sets)))

    def test_observed_relations(self):
        tag='05.15.26.36.47.57.67'
        x=o.shape(tag)
        y=g.rename(x,(3,1,4,5,0,6,2,7))
        seq=[(x,14),(y,o.score(x,y))]
        table=r.amounts(tag)
        keep=r.read(seq,{},table)
        self.assertTrue(all(keep.values()))
        self.assertEqual(keep,r.read(seq[::-1],{},table))
        perm=(5,2,0,1,7,3,6,4)
        self.assertEqual(keep,r.read([(g.rename(z,perm),n) for z,n in seq],{},table))
        self.assertTrue(r.read([(x,0),(x,1)],{},table)['apart_eq'])
        self.assertFalse(r.read([(x,0),(x,1)],{},table)['eq'])
        self.assertEqual(r.read([(x,0),(x,1)],{},table)['rank'],False)
        counts=r.possibilities(r.prices(y,table))
        self.assertEqual(sum(m.bit_count() for m in counts.values()),40320)
        self.assertEqual(counts[seq[1][1]]&1,1)

    def test_independent_checker(self):
        tag='05.15.26.36.47.57.67'
        x=o.shape(tag)
        good=dict(rows=[(x,14)])
        fp.check(o.pack(x),good,tag)
        with self.assertRaises(ValueError):
            fp.check(o.pack(x),dict(rows=[(x,13)]),tag)
        self.assertIsNone(fp.witness([(o.pack(x),o.reach(o.pack(x)))],dict(rows=[(x,15)])))


class Prices(unittest.TestCase):
    def test_two_prices(self):
        a=price.solve([(1,-2,True),(1,-1,False)])
        self.assertEqual(a,(F(2),F(2)))
        self.assertEqual(price.solve([(0,0,True),(-1,3,False)]),(F(1),F(3)))
        self.assertEqual(price.solve([(0,0,True),(1,-3,False)]),(F(3),None))
        self.assertIsNone(price.solve([(0,0,False)]))
        self.assertIsNone(price.solve([(1,-1,True)]))
        self.assertIsNone(wide.overlap((F(1),F(2)),(F(2),None)))
        self.assertIsNone(wide.overlap((F(1),F(2)),a))
        self.assertEqual(wide.overlap((F(3,2),F(5,2)),a),a)

    def test_all_short_constraints(self):
        terms=list(product(range(-2,3),range(-3,4),(False,True)))
        for u,v in product(terms,repeat=2):
            sol=price.solve([u,v])
            self.assertEqual(sol,price.solve([v,u]))
            for x in (F(5,4),F(3,2),F(2),F(5,2),F(3),F(5)):
                def yes(q):
                    a,b,tie=q
                    value=a*x+b
                    return value==0 if tie else value>0
                self.assertEqual(price.permits(sol,x),yes(u) and yes(v))

    def test_counts_by_number_of_links(self):
        profile=omit.ways((3,)*8)
        self.assertEqual(sum(profile),5651384)
        self.assertEqual(profile[7],786376)
        self.assertEqual(profile[:4],(1,28,378,3276))
        self.assertEqual(sum(i*i for i in profile),6541251444500)
        counts=[[7,2,1,2,1,1],[8,2,1,2,1,1]]
        other=[[7,2,1,2,1,1],[8,3,1,1,0,1],[9,2,1,1,0,1],[10,3,2,3,2,1]]
        self.assertEqual(omit.compatible(counts,other),1)
