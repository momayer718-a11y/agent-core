from fractions import Fraction
from itertools import combinations
from unittest import TestCase
from . import empty


class ExactReplacement(TestCase):
    def test_against_exhaustive_small_worlds(self):
        u=set(range(7))
        for weather in [list(range(7)),[5,2,3,6,1,4,0]]:
            for visible in [set(),{0,1,4},u]:
                for hit in [set(),visible&{0,4},visible]:
                    for e in range(len(u-visible)+1):
                        for a in 'PD':
                            for quota in [0,1,3,6,7]:
                                for target in [{0,1,6},{3},u]:
                                    results=[]
                                    for drying in combinations(sorted(u-visible),e):
                                        opened=hit|set(drying)
                                        outcome=sorted(weather,key=lambda p:(p in opened)!=(a=='P'))[:quota]
                                        results.append(len(target&set(outcome)))
                                    self.assertEqual(empty.expectation(weather,a,visible,hit,e,target,quota),
                                                     Fraction(sum(results),len(results)))

    def test_nontrivial_location_effect(self):
        args=(list(range(6)),'P',{0,2},{0},1,{0,1},2)
        self.assertEqual(empty.expectation(*args),Fraction(5,4))
        with self.assertRaises(ValueError):
            empty.expectation(list(range(6)),'R',{0},{0},1,{0},2)
