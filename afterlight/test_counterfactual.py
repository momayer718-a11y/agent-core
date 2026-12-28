"""Synthetic controls for the repair and recurrence analyses."""
import unittest
from . import world as w,repair,fault


def visitor(g,b,t,e,word):
    c=dict(id=w.key(g,b,t),gen=g,seed=b,task=t,incident=e,model=w.model(b,g),view=w.sky(b,w.body(g),e))
    return w.derive(c,{'seq':1,'see':1,'try':[],'end':word,'reject':0})


class Test(unittest.TestCase):
    def test_six_perfect_repairs(self):
        p=visitor(6,28,'S',0,'u'*10)
        y=visitor(7,28,'S',1,'w'*8+'v'*7+'ii')
        result=repair.inspect(p,y)
        self.assertTrue(result['needed'])
        self.assertEqual(len(result['repairs']),6)
        self.assertEqual({q['output'] for q in result['repairs']},{2,5,4})
        self.assertFalse(any(q['peak'] for q in result['repairs']))
        # A blank answer never benefits, and an optimal parent is not a repair candidate.
        self.assertFalse(repair.inspect(p,visitor(7,28,'S',1,None))['needed'])
        self.assertRaises(ValueError,repair.inspect,visitor(6,28,'S',0,'u'*11),y)
        self.assertRaises(ValueError,repair.inspect,p,visitor(7,28,'K',1,'v'))
        self.assertRaises(ValueError,repair.inspect,p,visitor(7,28,'S',0,'v'))

    def test_same_clock_no_feedback(self):
        x=visitor(8,28,'A',0,'u'*10)
        y=visitor(8,28,'B',1,'u'*10)
        self.assertTrue(fault.pair(x,y)['feedback'])
        # An extra leading operation leaves the position unchanged, but the breath differs.
        q=visitor(8,28,'B',1,'a'+'u'*10)
        self.assertTrue(fault.pair(x,q)['same'])
        self.assertFalse(fault.pair(x,q)['feedback'])
        self.assertRaises(ValueError,fault.pair,y,x)
        self.assertRaises(ValueError,fault.pair,x,visitor(6,28,'S',1,'u'*10))

    def test_classification(self):
        examples=[('u'*10,872),('u'*11,871),('a'+'u'*10,872),('a'+'u'*11,871),('v',5),(None,None)]
        self.assertEqual(len({fault.classify(s,t) for s,t in examples}),6)
        self.assertRaises(ValueError,fault.classify,'u'*10,871)
