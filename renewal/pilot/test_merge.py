"""Exhaust finite masks directly, separately from the two prefix algorithms."""
from itertools import combinations, product
from unittest import TestCase
from .merge import Fixed, closest, views


class ExactMinimum(TestCase):
    def test_small_domains(self):
        order = (3,0,5,4,2,1)
        board = set(order)
        masks = [frozenset(c) for n in range(5) for c in combinations(order, n)]
        def candidates(t):
            out = {}
            for x in masks:
                if len(x) == len(t.actual) and not ((x^t.actual)&t.locked):
                    k, = views(order, [x], 2)
                    out[k] = min(out.get(k,7),len(x-t.actual))
            return out
        for lock in (set(), {5,4}, {3}, board):
            left = [Fixed(x,frozenset(lock)) for x in masks]
            right = [Fixed(x,frozenset({2,3,5})) for x in masks[::4]]
            choices = {t:candidates(t) for t in left+right}
            for a,b in product(left,right):
                available = choices[a].keys() & choices[b].keys()
                want = min((choices[a][k]+choices[b][k] for k in available),default=None)
                self.assertEqual(closest(order,(a,b),2)['moves'],want)

    def test_forced_early_but_not_late(self):
        a = Fixed(frozenset(),frozenset({1}))
        b = Fixed(frozenset({1}),frozenset({1}))
        self.assertEqual(closest([0,1,2,3],(a,b),2)['at'], (2,1))
        self.assertEqual(closest([0,3,2,1],(a,b),2)['moves'], 0)
