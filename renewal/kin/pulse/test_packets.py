"""The reference order must not influence the cost or the number of solutions."""
from itertools import product,combinations
import unittest
from . import packets as p


class Packets(unittest.TestCase):
    def test_orientation(self):
        x=(3,3,1,0,0,0,0)
        y=(4,2,1,0,0,0,0)
        z=(4,1,1,1,0,0,0)
        for angles in product('01',repeat=5):
            sequence=''.join(angles)
            data=[[x,y] if i%2 else [x,z] for i in range(5)]
            rows=[pair[::-1] if bit=='1' else pair for bit,pair in zip(angles,data)]
            d=p.decode(rows)
            self.assertEqual(d['answers'],[sequence if sequence[0]=='0' else p.flip(sequence)])
            self.assertEqual(d['best'],6)
            for direction,cost in d['costs'].items():
                a,b=zip(*(pair[::-1] if bit=='1' else pair for bit,pair in zip(direction,rows)))
                self.assertEqual(cost,sum(p.distance(l,r) for side in (a,b) for l,r in combinations(side,2)))

    def test_equal_shapes(self):
        d=p.inspect([[(1,)*7,(1,)*7] for _ in range(5)])
        self.assertEqual(d['outcome'],'tied')
        self.assertEqual(d['pairs'],[0,10,0])
        self.assertEqual(len(d['answers']),16)
        self.assertIsNone(d['next'])
