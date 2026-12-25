"""Finite checks including all fixed wirings versus deferred assignment."""
from collections import Counter
from fractions import Fraction
from itertools import permutations
import unittest

from . import consume
from .loops import bits


class Consumption(unittest.TestCase):
    def test_exhaust(self):
        x=bits(range(8))
        item=consume.process([(x,)*3]*3,x,dict(yes=x,no=0),random_reference=False)
        self.assertEqual(item['yes']['uses'],3)
        self.assertEqual(item['yes']['score'],72)
        self.assertEqual(item['yes']['regenerated'],1)
        self.assertFalse(item['no']['uses'])
        once=consume.process([(x,)],x,dict(yes=x),random_reference=False)
        self.assertFalse(once['yes']['regenerated'])

    def test_orientation(self):
        truth=bits(range(8))
        for h in range(9):
            word=bits(range(8-h,16-h))
            laws=list(consume.reactions(word,truth,True))
            self.assertEqual(sum(p for w,v,p in laws),1)
            self.assertEqual(sum(v*p for w,v,p in laws),Fraction(3,2)*(h-4)**2-1)
            for w,v,p in laws:
                self.assertEqual(v,6*(w&truth).bit_count()-25)

    def test_reroute(self):
        x=bits(range(8))
        y=bits(range(4,12))
        z=bits(range(2,10))
        u=bits(range(7,15))
        surfaces=[(x,y,z),(x,z,u),(z,u,y)]
        starts=dict(a=x,b=y,z=z,e=u)
        for probe in (False,True):
            side=consume.process(surfaces,x,starts,True,probe,random_reference=False)
            total={k:Counter() for k in starts}
            for p in permutations(range(3)):
                body=[[sheet[i] for i in p] for sheet in surfaces]
                first=consume.process(surfaces,x,starts,False,probe,body,False)
                for k,v in first.items():
                    total[k].update(v)
            for name,record in side.items():
                for k,value in record.items():
                    self.assertEqual(value,total[name][k]/6)

    def test_permutation_orbit(self):
        x=bits(range(8))
        bank=[bits(q for q in range(16) if not q&(1<<j)) for j in range(4)]
        bank+= [consume.FULL^v for v in bank]
        self.assertEqual(len(set(bank)),8)
        self.assertEqual(consume.choices(bank,x).bit_count(),1)
        surface=[tuple(bank)]*8
        same=consume.process(surface,x,dict(s=x),False,random_reference=False)
        self.assertEqual(same['s']['uses'],1)
        mixed=consume.process(surface,x,dict(s=x),True,random_reference=False)['s']
        self.assertEqual(mixed['uses'],Fraction(9,2))
        self.assertEqual(mixed['regenerated'],Fraction(7,8))
        for k in range(1,9):
            self.assertEqual(mixed['at_least_'+str(k)],Fraction(9-k,8))
        broken=consume.process(surface,x,dict(s=x),True,random_reference=False,follow_rule='near')
        self.assertEqual(broken['s']['uses'],1)
