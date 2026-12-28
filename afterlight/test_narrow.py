"""Check one-clock prediction by direct enumeration without compressed first-item classes."""
from collections import Counter
from itertools import permutations
import unittest
from . import narrow as n,metrics as m,world as w


class Test(unittest.TestCase):
    def test_support(self):
        self.assertEqual(n.support(),288)

    def test_against_uncompressed(self):
        b=18
        for x,y in [(5,4),(3,4),(1,4),(3,0),(2,1)]:
            h=[dict(seed=b,k=k,p=dict(e=e),eligible=False,same=False,used=False,
                    both=False,changed=False,all_first=False,changed_first=False)
               for k,e in zip('KDS',(x,y,0),strict=True)]
            estimate=n.lottery(h)
            count=Counter()
            for ordering in permutations(n.INITIAL):
                for another in sorted(n.INITIAL):
                    def success(k,e):
                        top=m.winners(e)
                        if len(top)!=3:
                            return 0
                        t=next(i for i in ordering if i in top)
                        z=w.transmit(b,t,k)
                        return int(m.winners(z)==top and ordering[0] not in top and another not in top)
                    count[str(success('K',x)-success('D',y))]+=1
            self.assertEqual({k:v*120 for k,v in estimate['distribution'].items()},count)
            self.assertEqual(estimate['denominator'],36)
