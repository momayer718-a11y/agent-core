"""Exercise the relay with synthetic fixtures, separate from all recorded visits."""
import tempfile
import unittest
from pathlib import Path

from .. import verify as common,surface,reference,metrics as target,world as core
from . import verify,world as w,station,pages,metrics


def fixture(behaviour):
    h={}
    for g in (1,2,3):
        links=w.initial(1) if g==1 else w.advance(g,h)
        for c in w.wave(g,links):
            b=c['seed']
            if behaviour=='stop':
                t=None
            elif behaviour=='hit':
                k='K' if g==1 else w.PHYSICS[c['task']]
                if c['incident']==1:
                    t=next(i for i,x in enumerate(core.steps(b,2)) if target.row(b,1,x,k)['echo'])
                else:
                    t=reference.choices(c['view'])['first']
            else:
                t=reference.choices(c['view'])['first']
            answer=common.paths()[t] if t is not None else None
            info=dict(seq=len(h)+1,see=1,end=answer,reject=0)
            info['try']=['v']
            h[c['id']]=w.derive(c,info)
    return h


class Relay(unittest.TestCase):
    def test_every_peak(self):
        self.assertEqual(verify.design()['checked'],1008)
        h=fixture('first')
        self.assertEqual(verify.audit(1,h)['maxed'],162)
        result=metrics.results(h)
        for k in 'KD':
            s=result['arms'][k]['all']
            self.assertEqual(s['follow_both'],18)
            self.assertEqual(s['same_landing'],0)
            self.assertEqual(s['peak_both'],18)
            self.assertEqual(s['twice'],s['predicted'])

    def test_same_wins(self):
        h=fixture('hit')
        self.assertEqual(verify.audit(1,h)['maxed'],162)
        q=metrics.results(h)
        self.assertEqual(q['eligible']['twice']['both'],18)
        self.assertEqual(q['arms']['D']['eligible']['n'],0)
        self.assertFalse(q['prediction'])
        h[w.key(3,55,'K')]['case']['incident']=0
        self.assertRaises(ValueError,verify.audit,1,h)

    def test_no_wins(self):
        h=fixture('stop')
        self.assertEqual(verify.audit(1,h)['abstentions'],162)
        r=metrics.results(h)
        self.assertEqual(r['eligible']['n'],0)
        self.assertFalse(r['prediction'])
        self.assertEqual(r['arms']['K']['all']['twice']['neither'],18)

    def test_dead_end_and_gate(self):
        with tempfile.TemporaryDirectory() as td:
            p=Path(td).resolve()
            root,gate,lab,public=[p/x for x in ('private','gate','lab','public')]
            for path in (root,gate,public):
                path.mkdir()
            plan=station.initialize(root,gate,lab,[])
            h,roster,s=station.snapshot(root,plan,True)
            self.assertEqual(len(roster),18)
            self.assertEqual(len(s['pending']),18)
            entry=gate/roster[0][1]
            self.assertIn('AFTERLIGHT',surface.submit(entry,['haze']))
            self.assertIn('SEALED',surface.submit(entry,['fade','vi']))
            h,roster,s=station.snapshot(root,plan,True)
            self.assertEqual(verify.audit(1,h,False)['visits'],1)
            self.assertEqual(s['sealed'],1)
            self.assertEqual(len(roster),18)
            self.assertRaises(ValueError,station.release,root,1)
            h=fixture('first')
            for k,rec in h.items():
                (public/(k+'.md')).write_text(pages.page(rec))
            (public/'README.md').write_text(pages.index(1,h))
            self.assertEqual(pages.replay(1,True,{1:public}),h)
