"""Same visible clock. A fixed or a reassignable hidden address."""
import unittest
from . import unseen as u,metrics as m,world as w
from .relay import test_relay as fixture


class Test(unittest.TestCase):
    def test_every_visible_reading(self):
        self.assertEqual(u.validate()['scores'],222264)
        for x in [(0,0),None,(122,2)]:
            self.assertFalse(u.variants(8,'K',x,u.MAPS))

    def test_joint_cases(self):
        for b in (1,20,55,72):
            for k in 'KD':
                first=next(x for x in u.ROW[0] if m.row(b,1,x,k)['echo'])
                other=next(x for x in u.ROW[0] if x!=first)
                alt=u.ROW[1][0]
                c=u.pair(b,k,first,first,other)
                self.assertEqual(c['locked'],dict(n=12,keep=12,rotate=0,both=0))
                self.assertEqual(c['changed'],dict(n=36,keep=12,rotate=12,both=0))
                c=u.pair(b,k,first,first,alt)
                self.assertEqual(c['locked'],dict(n=12,keep=12,rotate=4,both=4))
                self.assertEqual(c['changed'],dict(n=36,keep=12,rotate=12,both=4))
                self.assertEqual(u.pair(b,k,first,alt,alt)['changed']['both'],12)
                self.assertRaises(ValueError,u.pair,b,k,other,first,first)

    def test_real_links_required(self):
        self.assertEqual(u.relay(fixture.fixture('stop')),[])
        h=fixture.fixture('hit')
        rows=u.relay(h)
        self.assertEqual(len(rows),18)
        self.assertTrue(all(q['real']==[True,True] and q['locked']['both']==12 for q in rows))
        h[w.key(3,55,'K')]['case']['incident']=0
        self.assertRaises(ValueError,u.relay,h)

    def test_nominated_pair(self):
        actions=[w.steps(20,2)[i] for i in (258,364)]
        self.assertEqual([[w.transmit(20,x,k) for k in 'KD'] for x in actions],[[1,6],[4,1]])
        self.assertEqual([[w.dose(x,e) for e in w.STATES] for x in actions],[[128,256,128,128,256,128,256]]*2)
