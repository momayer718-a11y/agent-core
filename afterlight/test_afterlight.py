"""Only synthetic bodies and disposable private workspaces. No participant is launched."""
import json
import tempfile
from collections import Counter
from itertools import product
from pathlib import Path
import unittest

from loam import station as s
from . import check, surface, extract, verify, station, world as w, pages, metrics as m


def fixture(a=1):
    h={}
    for g in w.waves(a):
        links=w.initial(a) if w.phase(g)==1 else w.advance(g,h)
        for c in w.wave(g,links):
            v=c['view']
            t=v['dust'].index(max(v['dust']))
            info=dict(seq=len(h)+1,see=1,reject=0,end=verify.paths()[t])
            info['try']=['s']
            h[c['id']]=w.derive(c,info)
    return h


class TestFold(unittest.TestCase):
    def test_anonymous(self):
        self.assertEqual(extract.verify(),22)
        rows,cols=extract.measure()
        exc=[col for i,col in enumerate(cols) if not any(y[i] for x,y in rows if x==7)]
        self.assertEqual(exc,['39'])
        self.assertEqual(len(w.ACTIONS),882)

    def test_different_words(self):
        self.assertEqual(check.affine('i'),(1,1))
        self.assertEqual(check.affine('oi'),(2,1))
        self.assertEqual(check.affine('ss'),(1,0))
        self.assertEqual(check.affine('u'),(1,881))

    def test_all_steps(self):
        v=w.sky(3,2,3)
        for letters in product('iuvwaoehs',repeat=3):
            word=''.join(letters)
            self.assertEqual(check.independent(word,v),dict(surface.evaluate(v,word),expr=word))
        for word in ('','A','a a','s'*49,'import','o\n','０','*'):
            self.assertRaises(ValueError,surface.evaluate,v,word)
            self.assertRaises(ValueError,check.independent,word,v)
        self.assertEqual(len(verify.paths()),882)

    def test_measurement(self):
        self.assertEqual([len(m.winners(e)) for e in range(7)],[6,12,6,3,3,3,3])
        self.assertEqual(set(m.winners(1))&set(m.winners(0)),set(m.winners(0)))
        for b in range(1,37):
            a,d=[{x for x in m.winners(1) if m.row(b,1,x,k)['echo']} for k in 'KD']
            self.assertEqual([len(a),len(d),len(a&d)],[2,2,0])
            self.assertFalse(any(m.row(b,1,x,'B')['echo'] for x in w.ACTIONS))
            for k in 'DS':
                for j in range(126):
                    r=w.route(b,j,k)
                    self.assertEqual(Counter(r),Counter(w.STATES))
                    self.assertEqual([i for i,t in enumerate(r) if t==i],[0])

    def test_panel_and_scope(self):
        for a in w.STAGES:
            h=fixture(a)
            self.assertEqual(verify.audit(a,h)['maxed'],288)
            self.assertEqual(m.results(h,a)['seeds'],18)
            for r in h.values():
                c=r['case']
                self.assertEqual(set(r['view']),{'dust','sight'})
                if w.phase(c['gen'])==2:
                    role=w.ROLES[c['incident']]
                    z=h[w.key(c['gen']+2,c['seed'],role)]
                    self.assertEqual(z['view'],c['view'])
                    self.assertEqual(c['model'],z['case']['model'])
            self.assertEqual(sum(len(w.order(g)) for g in w.waves(a)),288)

    def test_private_gate(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d).resolve()
            gate=root/'gate'
            lab=root/'lab'
            r=root/'local'
            for a in (gate,r):
                a.mkdir()
            plan=station.prepare(r,gate,lab,1)
            self.assertEqual(station.snapshot(r,plan,True)[2]['sealed'],0)
            p=gate/plan['names'][0]
            self.assertIn('AFTERLIGHT',surface.submit(p,['haze']))
            self.assertIn('Still open',surface.submit(p,['bend','bad!']))
            self.assertIn('sand',surface.submit(p,['bend','uo']))
            self.assertIn('SEALED',surface.submit(p,['fade','s']))
            self.assertEqual('SEALED',surface.submit(p,['fade','u']))
            h,_,state=station.snapshot(r,plan,True)
            self.assertEqual(len(h),1)
            self.assertFalse(s.database(gate,p.name).exists())
            self.assertEqual(p.read_bytes(),s.CLOSED)
            self.assertTrue(s.database(r/'archive',p.name).exists())
            self.assertEqual(next(iter(h.values()))['info']['reject'],1)
            self.assertEqual(state['sealed'],1)
            self.assertEqual(len(state['pending']),17)
            station.verify(r)

    def test_public_read(self):
        with tempfile.TemporaryDirectory() as dirname:
            p=Path(dirname)
            h=fixture()
            for k,r in h.items():
                (p/(k+'.md')).write_text(pages.page(r))
            (p/'README.md').write_text(pages.index(1,h))
            self.assertEqual(pages.replay(1,stores={1:p}),h)
            f=p/(next(iter(h))+'.md')
            f.write_text(f.read_text().replace('AFTERLIGHT','tampered'))
            self.assertRaises(ValueError,pages.replay,1,True,{1:p})

    def test_reference_cannot_be_moved_into_first(self):
        for i in (1,2):
            self.assertEqual(set(w.initial(i).values()),{0})
            self.assertTrue(all(v['view']['dust']==[1]*882 for v in w.wave(w.waves(i)[0],w.initial(i))))


if __name__=='__main__':
    unittest.main()
