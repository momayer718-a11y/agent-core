"""Small worlds tested by direct enumeration. Two peaks, only one transmits."""
from itertools import combinations,permutations
from fractions import Fraction
import unittest
from . import visibility as v


class Sparse(unittest.TestCase):
    def test_hit_and_unseen_final_choice(self):
        for n in range(2,8):
            for k in range(1,n+1):
                placements=list(combinations(range(n),k))
                for d in range(n+1):
                    touched=sum(min(h)<d for h in placements)
                    self.assertEqual(v.peak(n,k,d),Fraction(touched,len(placements)))
        for args in ((5,1,-1),(0,0,0),(3,2,4)):
            self.assertRaises(ValueError,v.peak,*args)

    def test_adaptive_strategy_cannot_identify_the_hidden_peak(self):
        # Addresses are consecutive. Scores are observed one at a time.
        # Privately, peaks A and B are different. Display both as 5.
        worlds=list(permutations('AB1234'))
        for d in range(1,7):
            full=target=0
            for table in worlds:
                choices=list(range(len(table)))
                offset=1
                for _ in range(d):
                    where=choices.pop(offset%len(choices))
                    if table[where] in 'AB':
                        full+=1
                        target+=int(table[where]=='A')
                        break
                    offset=3*where+int(table[where])
            self.assertEqual(Fraction(full,len(worlds)),v.peak(6,2,d))
            self.assertEqual(Fraction(target,len(worlds)),v.peak(6,2,d)/2)

    def test_frontier(self):
        obj=v.estimate()
        self.assertEqual([r['looks'] for r in obj['thresholds']],[50,111,154])
        for r in obj['thresholds']:
            x,t=r['looks'],Fraction(r['goal'])
            self.assertLess(v.peak(882,12,x-1),t)
            self.assertGreaterEqual(v.peak(882,12,x),t)
        for r in obj['table']:
            self.assertEqual(Fraction(r['peak']),6*Fraction(r['same']))
            self.assertEqual(Fraction(r['fresh']),3*Fraction(r['same']))
            self.assertEqual(Fraction(r['same']),7*Fraction(r['two_stages']))
