"""Synthetic positive, ambiguous and misleading profiles."""
from itertools import permutations
import json
import unittest
from . import screens as s,equivalence as eq,world as w
from .surface import dump


class Test(unittest.TestCase):
    def test_identity(self):
        a=s.Sky(frozenset([17,19]),11)
        b=s.Sky(frozenset([17,19,21]),11)
        c=s.Sky(frozenset([21]),18)
        z=s.Sky(frozenset([92,12,195]),11)
        examples=[(b,(21,11),z),(b,(19,11),z),(b,(21,11),c),
                  (a,(19,11),z),(b,(None,0),z)]
        for order in permutations([a,b,c]):
            results=s.identify(examples,order)
            self.assertEqual([r['complete'] for r in results],[True,False,False,False,False])
            self.assertEqual([r['used'] for r in results],[True,False,True,False,False])
        self.assertRaises(ValueError,s.recover,[a,b,b,c])
        self.assertRaises(ValueError,s.recover,[a,a,b,c])
        self.assertRaises(ValueError,s.recover,[a,c])

    def test_wrong_score(self):
        self.assertEqual(eq.evidence(6,64,3)['possible'],0)
        self.assertEqual(eq.evidence(6,64,6)['possible'],13)
        self.assertEqual(json.loads(dump(eq.proof())),json.loads((w.HERE/'equivalence.json').read_text()))

    def test_full_view(self):
        for b in range(1,37):
            alternate=eq.replace(b)
            self.assertEqual(len(alternate),882)
            for a in eq.PEAKS:
                self.assertNotEqual(a,alternate[a])
                self.assertEqual(eq.V[a],eq.V[alternate[a]])
                self.assertEqual(w.transmit(b,alternate[a],'K'),w.transmit(b,a,'D'))
