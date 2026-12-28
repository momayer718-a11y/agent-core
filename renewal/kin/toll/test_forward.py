"""Recount by starting at the first view and expanding choices forward."""
from collections import Counter, defaultdict
from itertools import combinations
from fractions import Fraction
import unittest
from . import inverse, letters, relay, theory as th


def assignments(m):
    # A compatible side must take exactly two pairs and one of the unused objects.
    lone=sorted(set(range(10))-set(i for edge in m for i in edge))
    assert len(lone)==2
    return frozenset(tuple(sorted((*q,*r,lone[0]))) if 0 in (*q,*r,lone[0])
                     else tuple(sorted(set(range(10))-set((*q,*r,lone[0]))))
                     for q,r in combinations(m,2))


def walk():
    all_sets={m:assignments(m) for m in th.all_matchings()}
    emission=defaultdict(list)
    for m,options in all_sets.items():
        for z in options:
            emission[z].append(m)
    # Fix the first impression, not the middle. Count paths, not likelihood ratios.
    start=next(iter(all_sets))
    x=all_sets[start]
    sizes=Counter()
    never=Counter()
    dubious=0
    for z in x:
        for m in emission[z]:
            y=all_sets[m]
            s=x&y
            for t in y:
                for n in emission[t]:
                    k=all_sets[n]
                    match=len(s&k)
                    sizes[match]+=1
                    if z==t:
                        never[match]+=1
                    if not match and not x.isdisjoint(k):
                        dubious+=1
    return sizes,never,dubious


class Theory(unittest.TestCase):
    def test_relay(self):
        d=relay.gather()
        sizes,never,dubious=walk()
        self.assertEqual(d['relay'],sizes)
        self.assertEqual(d['same_parent'],never)
        self.assertEqual(d['fixed'],Counter({k:v*6 for k,v in never.items()}))
        self.assertEqual(d['all_pairs_still_possible'],dubious)
        self.assertEqual(d['unchanging_probability'],'1/36')
        self.assertEqual(sum(sizes.values()),1350**2)

    def test_uniform(self):
        r=inverse.potential()
        self.assertEqual(r['p_blind'],r['p_global'])
        self.assertEqual(r['p_blind'],'1/4725')
        self.assertEqual(r['origins'][1],22)
        pairs=letters.calculate()
        self.assertEqual(sum(p['related'] for p in pairs),225)
        self.assertEqual(sum(p['independent'] for p in pairs),4725)
        self.assertEqual(sum(Fraction(p['p']) for p in pairs),1)
        marks=set(th.all_matchings())
        self.assertEqual(len(marks),4725)
        self.assertTrue(all(assignments(m)==set(th.candidates(m)) for m in marks))

    def test_step_counts(self):
        self.assertEqual(th.exact(0),1)
        self.assertEqual(th.exact(1),Fraction(1,6))
        self.assertEqual(th.exact(2),Fraction(1,30))
        self.assertEqual(th.exact(3),Fraction(3,250))
        p=Fraction(1)
        for i in range(1,15):
            p=p/6+(1-p)/150
            self.assertEqual(th.exact(i),p)
