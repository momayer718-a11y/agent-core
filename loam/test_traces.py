import unittest
from fractions import Fraction
from . import traces as t


class Traces(unittest.TestCase):
    def test_piece(self):
        expr='(x<5)*(0<y<9)*(y%4 or x==y//2-1)*(x>0 or 5<y<8)'
        result=t.components(expr,t.LEFT)
        self.assertTrue(result['active'])
        piece,=result['matched']
        self.assertEqual(piece['zero'],dict(area=0,flipped=28))
        self.assertEqual(piece['one'],dict(area=58,flipped=30))
        self.assertFalse(t.components('4>=x',t.LEFT)['active'])

    def test_dormant_and_duplicate_nodes(self):
        self.assertFalse(t.components('0*(x<5) or y<3',t.LEFT)['active'])
        self.assertFalse(t.components('0*(x<5) or ((x<5) and 0)',t.LEFT)['active'])
        both=t.components('(x<5)*(x<5)*(y<7)',t.LEFT)['matched']
        self.assertEqual(len(both),2)
        for part in both:
            self.assertEqual(part['one']['flipped'],0)
            self.assertEqual(part['zero']['flipped'],35)
        self.assertTrue(t.components('not x>=5 and y<4',t.LEFT)['active'])
        self.assertTrue(t.components('(4>=x) and y<4',t.LEFT)['active'])

    def test_empty(self):
        self.assertEqual(t.empty_contrast(t.LEFT,t.LEFT,{0,1})[0],1)
        self.assertIsNone(t.empty_contrast(t.LEFT,set(),t.LEFT)[0])
        self.assertEqual(t.empty_contrast({0,1},{0,2},{1})[0],Fraction(97,98))
        self.assertEqual(t.empty_contrast({0,1},{1,2},{1,2})[0],0)

    def test_statistics_and_missing(self):
        z=t.sign([1]*7+[0]*5)
        self.assertEqual(z['p'],1/64)
        self.assertIsNone(t.sign([0]*3)['p'])
        self.assertEqual(t.sign([1,-1,0])['p'],1)
        self.assertEqual(t.paired({},'P',1,'blank',t.HOLDOUT)['missing'],24)
        self.assertEqual(set(t.PILOT)&set(t.HOLDOUT),set())

    def test_cycle(self):
        d={t.world.key(0,i,'D'):dict(same=i%2==0,gap=i%2==0,opposite=i%2==1)
           for i in range(1,5)}
        self.assertTrue(t.cycles(d,0,'D')['alternation'])
        self.assertTrue(t.cycles(d,0,'D')['double_return'])
        self.assertFalse(t.cycles(d,0,'D')['three'])
        self.assertEqual(t.cycles(d,0,'D')['first'],2)
