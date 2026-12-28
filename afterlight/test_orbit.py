"""Keep no preview, an uninformative preview, and an informative one distinct."""
import unittest
from . import orbit,world as w,verify


class Orbit(unittest.TestCase):
    def test_three_observation_levels(self):
        cases=w.wave(4,{w.key(4,b,t):w.ROLES.index(t) for b,t in w.order(4)})
        by={c['incident']:c for c in cases if c['seed']==6}
        def examine(tries):
            records={}
            for i,c in by.items():
                info=dict(seq=i+1,see=1,end='i',reject=0)
                info['try']=tries if i==4 else []
                records[i]=w.derive(c,info)
            return orbit.study((1,4,5),records)
        x=examine([])
        self.assertEqual(x['inverse_upper_bound'],4)
        self.assertEqual(x['aliases'][0]['previews'],0)
        y=examine([verify.paths()[468]])
        self.assertEqual(y['aliases'][0]['previews'],1)
        self.assertEqual(y['aliases'][0]['informative'],490)
        self.assertFalse(y['aliases'][0]['hit'])
        different=next(t for t in w.ALL if by[4]['view']['dust'][t]!=by[5]['view']['dust'][t])
        z=examine([verify.paths()[different]])
        self.assertTrue(z['aliases'][0]['hit'])
