"""Use synthetic visits to separate what was measured from what could have been measured."""
import unittest
from . import shadows,world as w


def single(k,e,words,end):
    case=dict(seed=27,model=w.model(27,6),gen=6,view=w.sky(27,2,e),
              id=w.key(6,27,k),task=k,incident=e)
    return w.derive(case,{"seq":1,"see":1,"try":words,"end":end,"reject":0})


class Test(unittest.TestCase):
    def test_after_only(self):
        p=shadows.pair(single('K',5,['w'],'ii'),single('S',4,['w'],'ii'))
        self.assertFalse(p['hit'])
        self.assertTrue(p['diff_after'])
        self.assertTrue(p['equal'])
        self.assertFalse(p['same_value'])

    def test_before_only(self):
        p=shadows.pair(single('K',5,['ii'],'w'),single('S',4,[],'w'))
        self.assertTrue(p['hit'])
        self.assertFalse(p['diff_after'])
        self.assertEqual(p['readings'][0]['trials'][0],dict(t=2,gain=4,alternative=8,distinct=True))
        self.assertTrue(p['equal'])
        self.assertTrue(p['same_value'])

    def test_exclusions_and_mismatch(self):
        a=single('K',5,[],None)
        for other in [1,2,3,5,6]:
            self.assertIsNone(shadows.pair(a,single('S',other,[],None)))
        v=single('S',4,[],None)
        self.assertFalse(shadows.pair(a,v)['equal'])
        v['case']['model']='unknown'
        self.assertRaises(ValueError,shadows.pair,a,v)
