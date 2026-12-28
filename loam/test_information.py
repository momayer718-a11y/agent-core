from collections import defaultdict
from itertools import combinations
import unittest
from . import information as info


class Missing(unittest.TestCase):
    def test_exhaustive_small_field(self):
        order=[2,5,1,3,6,0,4,8,7]
        fruit={1,2,4,7}
        grouped=defaultdict(list)
        for n in range(6):
            for v in combinations(order,n):
                grouped[info.crops(order,v,2)].append(frozenset(v))
        for pair,sets in grouped.items():
            parts=info.recover(order,*pair,2,5)
            self.assertEqual(parts.on,frozenset.intersection(*sets))
            self.assertEqual(parts.off,set(order)-frozenset.union(*sets))
            for trial in sets:
                same_size=[f for f in sets if len(f)==len(trial)]
                same_n=[f for f in same_size if len(f&fruit)==len(trial&fruit)]
                self.assertEqual(parts.totals(trial,fruit),(len(sets),len(same_size),len(same_n)))

    def test_invalid(self):
        with self.assertRaises(ValueError):
            info.recover([0,1,2,3,4],{0,1},{0,4},2,3)

    def test_empty(self):
        a=info.recover(list(range(100)),set(range(18)),set(range(18)))
        self.assertEqual(a.totals(set(),set()),(1,1,1))
        self.assertFalse(a.free)
