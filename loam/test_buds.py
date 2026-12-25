import unittest
from . import book,buds


def observation(e):
    return book.derive('07-F0',{'seq':1,'see':1,'try':[],'reject':0,'end':e},{})


class Fragments(unittest.TestCase):
    def test_proper_causal_and_operational(self):
        r=observation('x<5 and y<8 or x==5 and y>4 or x>7 and y<4 and x+y>9')
        target=frozenset(i for i in range(100) if i%10<5 and i//10<8)
        self.assertEqual(buds.fragments(r)[target],('x<5 and y<8',))
        self.assertTrue(buds.missing(observation('y<4 and x<5 or y==4 and x<3 or y==7 and x<5'),target))
        self.assertFalse(buds.missing(r,target))
        self.assertFalse(buds.missing(observation('x<5 and y<8'),target))
        self.assertEqual(buds.rectangle([0,74]),target)
        self.assertNotEqual(buds.rectangle([0,73]),target)

    def test_ignored_whole_empty_and_non_subset(self):
        for e in [None,'x<5','x<5 and y<8','(x<2) or (x<2)','x<2 or x>9','(x<1)*0+(x<2)']:
            self.assertFalse(buds.fragments(observation(e)),e)
        self.assertEqual(len(buds.fragments(observation('x<2 or x==3'))),2)
