from collections import Counter
from fractions import Fraction
from itertools import permutations
import unittest
from .rebound import transfers


class Rain(unittest.TestCase):
    def test_same_shuffle(self):
        # Every joint count of target and selected is represented, including empty sets.
        n = 5
        for m in range(n+1):
            marked = set(range(m))
            for a in range(m+1):
                for b in range(n-m+1):
                    target = set(range(a)) | set(range(m,m+b))
                    for arm in 'PD':
                        scores = [Counter() for _ in range(n+1)]
                        for order in permutations(range(n)):
                            ranked = sorted(order, key=lambda i: (i in marked) != (arm=='P'))
                            for q, score in enumerate(scores):
                                d = len(target.intersection(ranked[:q]))-len(target.intersection(order[:q]))
                                score[d] += 1
                        for q, score in enumerate(scores):
                            law = {i: Fraction(j,sum(score.values())) for i,j in score.items()}
                            self.assertEqual(transfers(n,target,marked,arm,q),law)
