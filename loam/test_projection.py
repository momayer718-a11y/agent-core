from fractions import Fraction
from itertools import combinations, permutations
import unittest
from .projection import chance, stripes


class Lines(unittest.TestCase):
    def test_shapes(self):
        self.assertEqual(stripes(set(range(20)))[::2], ('y', {0, 1}))
        self.assertEqual(stripes(set(range(1,100,10)))[::2], ('x', {1}))
        self.assertIsNone(stripes({1, 9}))
        self.assertIsNone(stripes(set()))

    def test_every_weather(self):
        labels = (0, 0, 1, 1, 2)
        orders = tuple(permutations(range(5)))
        for n in range(6):
            for p in combinations(range(5), n):
                priority = set(p)
                ordered = [sorted(order, key=lambda i: i not in priority) for order in orders]
                for quota in range(6):
                    observed = [{labels[i] for i in o[:quota]} for o in ordered]
                    for mask in range(8):
                        target = {i for i in range(3) if (mask >> i) & 1}
                        self.assertEqual(chance(labels, target, priority, quota),
                                         Fraction(observed.count(target), len(orders)))

    def test_five_lines(self):
        labels = tuple(i//10 for i in range(100))
        target = {3,4,5,8,9}
        def run(counts):
            opened = {10*y+j for y, n in zip(sorted(target), counts) for j in range(n)}
            return chance(labels, target, opened, 18)
        self.assertEqual(run([4,5,5,7,10]), Fraction(198321962,206253075))
        self.assertEqual(run([3,3,3,4,5]), 1)
        self.assertEqual(run([1,2,2,3,5]), Fraction(435897,36949857))
        self.assertEqual(run([10]*5), Fraction(17487492505125,18053528883775))
