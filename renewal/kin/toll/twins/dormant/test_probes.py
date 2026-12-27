"""Control paths constructed without any real visits."""
from copy import deepcopy
import unittest
from . import world as w, probes as p
from .test_dormant import replay_fixture,make


def ideal():
    h=replay_fixture(lambda g,b,t:w.start(b,t[1]) if g==13 else None)
    for b in w.SEEDS:
        for t in w.HOT:
            k=w.key(13,b,t)
            c=h[k]['case']
            if t[-1] in 'NZ':
                h[k]=make(c,h[k]['info']['seq'],None,'01239')
    return h


class TestProbes(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.h=ideal()
        cls.d=p.compute(cls.h)

    def test_intervention_pairs(self):
        self.assertEqual(self.d['profiles']['E']['all']['exact_joint'],56)
        self.assertEqual(self.d['profiles']['W']['all']['exact_joint'],56)
        self.assertEqual(self.d['profiles']['Z']['all']['joint'],0)
        self.assertEqual(self.d['profiles']['L']['all']['top'],28)
        for arm,number in [('WE_all',56),('WE_different',0),('WE_unchanged',56)]:
            r=self.d['contrasts'][arm]['joint']
            self.assertEqual((r['n'],r['diff']),(number,0))
        for arm in ('EZ','WN'):
            r=self.d['contrasts'][arm+'_all']['joint']
            self.assertEqual((r['n'],r['diff'],r['more'],r['loo_min'],r['loo_max']),(56,56,14,1.0,1.0))
        self.assertTrue(all(not q['both_continuous'] for q in self.d['pairs'] if q['mode']=='W'))

    def test_swaps(self):
        for name,dist in self.d['exchanges'].items():
            self.assertEqual((dist['actual'],dist['mean'],dist['equal'],dist['more']),(56,28,1,0))
            self.assertEqual(sum(dist['hist'].values()),16384)

    def test_unseen_is_joint_not_the_sum(self):
        h=deepcopy(self.h)
        g=3
        r=h[w.key(g,1,'FX')]
        trial1=w.rename(1,g,w.row(1)['zones']['Y'])+' '+w.rename(1,g,w.start(1,'X'))
        trial2=w.rename(1,g,w.row(1)['zones']['X'])+' NN'
        r['info']['try']=[trial1,trial2]
        h[r['case']['id']]=w.derive(r['case'],r['info'])
        d=p.trail(h,1,'FX')
        self.assertFalse(d['hit']['full']['absent'])
        self.assertFalse(d['same_wire']['full']['absent'])
        self.assertTrue(d['joint']['full']['absent'])
        self.assertTrue(d['same_wire']['end']['absent'])
        self.assertEqual(d['same_wire']['full']['last_gap'],9)
        self.assertEqual(d['exact_joint']['full']['last_gap'],12)

    def test_all_observers_same_but_half_right(self):
        h=deepcopy(self.h)
        for b in w.SEEDS:
            for t in w.COLD:
                r=h[w.key(13,b,t+'E')]
                h[r['case']['id']]=make(r['case'],r['info']['seq'],w.start(b,'X'),w.row(b)['zones']['X'])
        d=p.compute(h)
        self.assertTrue(all(r['group']=='same' for r in d['pairs'] if r['mode']=='E'))
        self.assertEqual(d['profiles']['E']['all']['exact_joint'],28)
        self.assertEqual(d['exchanges']['direction_exact_joint']['equal'],16384)
        self.assertEqual(d['exchanges']['endpoint_exact_joint']['equal'],1)

    def test_effective_and_unchanged_clears(self):
        h=replay_fixture(lambda g,b,t:w.start(b,t[1]) if b==5 and t[0]=='F' else None)
        d=p.compute(h)
        x=d['contrasts']['WE_different']['joint']
        self.assertEqual((x['n'],x['seeds'],x['loo_min']),(2,1,None))
        self.assertEqual(d['contrasts']['WE_unchanged']['joint']['n'],54)
        self.assertTrue(all(sum(v['hist'].values())==16384 for v in d['exchanges'].values()))


if __name__=='__main__':
    unittest.main()
