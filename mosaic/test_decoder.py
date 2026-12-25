from collections import Counter
from fractions import Fraction
import itertools
import unittest

from . import decoder, drift, measure
from .host import SITES


class TestAttribution(unittest.TestCase):
    def test_decision(self):
        self.assertEqual(decoder.winners([10,8,10]),(Fraction(1,2),0,Fraction(1,2)))
        m=[[16,8,8],[8,16,8],[8,8,16]]
        tie=[[12]*3]*3
        self.assertEqual(decoder.permutations_total([m,m])[:2],(6,Fraction(1,36)))
        self.assertEqual(decoder.permutations_total([m,tie])[:2],(4,Fraction(1,6)))
        self.assertEqual(decoder.permutations_total([tie])[:2],(1,1))

    def test_permutation_against_brute_force(self):
        ms=[[[16,10,10],[10,10,8],[10,12,12]],
            [[8,10,16],[10,14,14],[12,10,12]],[[8]*3]*3]
        observed,reference,_=decoder.permutations_total(ms)
        def scores(x):
            return [(index,decoder.winners(row)) for index,row in enumerate(x)]
        vals=[]
        for triple in itertools.product(itertools.permutations(range(3)),repeat=3):
            vals.append(sum(r[q[j]] for matrix,q in zip(ms,triple,strict=True) for j,r in scores(matrix)))
        self.assertEqual(vals[0],observed)
        self.assertEqual(reference,Fraction(sum(x>=observed for x in vals),len(vals)))

    def test_fresh_layout(self):
        combos=Counter()
        transfers=set()
        for i in drift.ISLES:
            c=drift.land(i)
            transfers.add((drift.model(i,'p'),drift.model(i,'f')))
            self.assertEqual(drift.model(i,'s'),drift.model(i,'f'))
            self.assertNotEqual(drift.model(i,'p'),drift.model(i,'f'))
            for g in 'pf':
                combos[g,drift.model(i,g),c.source,c.want]+=1
            for a in drift.ARMS:
                self.assertEqual(sum(c.labels[a][:8]),0)
                wanted=8 if a==c.source else 6 if a=='M' else 4
                self.assertEqual(measure.raw(c.labels[a],c.labels[c.source],range(8)),wanted)
                v=drift.view(i,'p',a,{})
                self.assertEqual(Counter(t[-1] for t in v['surface']),{'·':8,'阴':4,'阳':4})
                prior={(i,'p',a):list(range(2,10))}
                s=drift.view(i,'s',a,prior)['table']
                f=drift.view(i,'f',a,prior)['table']
                self.assertEqual([x[1:] for x in s],f)
                self.assertEqual({drift.ids(i,'f')[j] for j,r in enumerate(f) if r==['·']},set(range(2,10)))
            for p in range(0,8,2):
                self.assertEqual(sorted(c.labels['M'][p:p+2]),sorted([c.labels['X'][p],c.labels['Y'][p]]))
        self.assertEqual(len(transfers),12)
        self.assertEqual((len(combos),set(combos.values())),(32,{1}))

    def test_all_seats(self):
        data=[row for g in (0,1) for row in drift.seats(g)]
        self.assertEqual(len(set(row[0] for row in data)),144)
        self.assertEqual(Counter(row[2] for row in data),dict.fromkeys('psf',48))
