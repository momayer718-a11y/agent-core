"""Instrument-only tests. Fixture responses never appear in the visitor index."""
import tempfile
import unittest
from pathlib import Path
from .. import verify as base,surface
from . import verify,world as w,station,pages,metrics


def sample(strategy):
    h={}
    for c in w.wave(4,w.initial(1)):
        b=c['seed']
        trial=w.experiment(b)
        idx=w.TRIALS.index(c['task']) if strategy=='first' else 0
        target=trial['trio'][idx]
        path=base.paths()[target] if strategy!='pass' else None
        info=dict(seq=len(h)+1,see=1,end=path,reject=0)
        info['try']=[]
        h[c['id']]=w.derive(c,info)
    return h


class Prism(unittest.TestCase):
    def test_first(self):
        h=sample('first')
        self.assertEqual(verify.audit(1,h)['visits'],54)
        q=metrics.result(h)['summary']
        self.assertEqual(q['complete'],18)
        self.assertEqual(q['same'],0)
        self.assertEqual(q['distinct'],{3:18})
        self.assertEqual(q['rearranged']['at_least'],1)
        self.assertEqual(q['rearranged']['permutations'],6**18)
        self.assertEqual(q['echo'],{'K':18,'D':18})
        for v in q['targets'].values():
            self.assertEqual((v['first'],v['elsewhere'],v['higher']),(18,0,18))

    def test_same(self):
        q=metrics.result(sample('fixed'))['summary']
        self.assertEqual(q['complete'],0)
        self.assertEqual(q['matched'],18)
        self.assertEqual(q['same'],18)
        self.assertEqual(q['rearranged']['fraction'],'1')
        for v in q['targets'].values():
            self.assertEqual((v['higher'],v['flat'],v['lower']),(0,18,0))

    def test_missing(self):
        h=sample('pass')
        self.assertEqual(verify.audit(1,h)['maxed'],0)
        q=metrics.result(h)['summary']
        self.assertEqual(q['same'],0)
        self.assertEqual(q['matched'],0)
        self.assertEqual(q['echo'],{'K':0,'D':0})

    def test_station(self):
        with tempfile.TemporaryDirectory() as td:
            p=Path(td).resolve()
            root,gate,lab,public=[p/v for v in ['data','gates','lab','pages']]
            for path in (root,gate,public):
                path.mkdir()
            plan=station.initialize(root,gate,lab,[])
            _,_,q=station.snapshot(root,plan,True)
            self.assertEqual(len(q['pending']),54)
            k=gate/plan['names'][0]
            self.assertIn('AFTERLIGHT',surface.submit(k,['haze']))
            self.assertIn('SEALED',surface.submit(k,['fade','i']))
            h,_,q=station.snapshot(root,plan,True)
            self.assertEqual(q['sealed'],1)
            self.assertEqual(len(q['pending']),53)
            self.assertEqual(verify.audit(1,h,False)['visits'],1)
            for key,r in h.items():
                (public/(key+'.md')).write_text(pages.page(r))
            (public/'README.md').write_text(pages.index(1,h))
            self.assertEqual(pages.replay(1,False,{1:public}),h)
            self.assertRaises(ValueError,pages.replay,1,True,{1:public})
