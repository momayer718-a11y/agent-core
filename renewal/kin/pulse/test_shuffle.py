"""Small examples including a forced repair and an impossible off-diagonal inventory."""
import unittest
from . import shuffle as s


class Surrogates(unittest.TestCase):
    def test_all_margin_preserving(self):
        x=[[4,2,2],[2,2,2],[2,2,6]]
        expected=[8,6,10]
        for mode in s.METHODS:
            for i in range(24):
                grid=s.arranged(x,mode,1,'A',i)
                self.assertEqual(grid,s.arranged(x,mode,1,'A',i))
                self.assertEqual(expected,list(map(sum,grid)))
                self.assertEqual(expected,list(map(sum,zip(*grid))))
                if mode!='permutation':
                    self.assertEqual(grid,list(map(list,zip(*grid))))
                if mode=='diagonal':
                    self.assertEqual([grid[j][j] for j in range(3)],[4,2,6])

    def test_nonuniform_repairs(self):
        obs=[[2,6,2],[6,0,0],[2,0,0]]
        for n in range(32):
            self.assertEqual(s.arranged(obs,'diagonal',7,'Z',n),obs)
        with self.assertRaises(ValueError):
            s.arranged([[0,4],[2,0]],'diagonal',1,'A',0)
        with self.assertRaises(ValueError):
            s.arranged([[1,2],[2,1]],'diagonal',1,'A',0)
