"""Synthetic regressions. These are not visits and never enter the study ledger."""
from collections import Counter
from contextlib import redirect_stdout
from copy import deepcopy
import io
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from . import audit,check,metrics as m,origins,pages,station,surface,verify,world as w


def make(c,seq,e=None,zone='01234'):
    b,g=c['seed'],c['gen']
    expr=w.rename(b,g,zone)+' '+(w.rename(b,g,e) or 'NN')
    return w.derive(c,dict(seq=seq,end=expr,see=1,reject=0,**{'try':[expr]}))


def replay_fixture(mode):
    h={}
    for g in range(1,14):
        links=w.initial() if g==1 else w.advance(g,h)
        for i,c in enumerate(w.wave(g,links),1):
            b,t=c['seed'],c['task']
            z=t[1]
            edge=mode(g,b,t)
            h[c['id']]=make(c,i+56*((g-1)%4),edge,w.row(b)['zones'][z])
    return h


class TestDormant(unittest.TestCase):
    def test_foundations(self):
        self.assertEqual(verify.design(False),0)
        self.assertTrue(all(p.is_file() for p in station.sources().values()))
        self.assertEqual(len({w.key(g,b,t) for g in range(1,14) for b,t in w.order(g)}),924)
        self.assertEqual(sum(r['source'] is not None for b in w.SEEDS
                             for r in w.row(b)['start'].values()),17)

    def test_copy_and_erasure(self):
        h=replay_fixture(lambda g,b,t:w.start(b,t[1]))
        for b in w.SEEDS:
            for t in w.COLD:
                x=m.chain(h,b,t)
                self.assertTrue(x['exact'] and x['functional'])
                self.assertEqual(x['charged'],12 if t[0]=='P' else 0)
                self.assertTrue(m.endpoint(h,b,t+'W')['exact_joint'])
                self.assertTrue(m.endpoint(h,b,t+'E')['effective_clear'])
                self.assertEqual(m.endpoint(h,b,t+'E')['route'],'erased')
                self.assertEqual(m.endpoint(h,b,t+'W')['route'],'same')
                self.assertEqual(m.endpoint(h,b,'L'+t[1])['route'],'installed')
                self.assertTrue(m.pair(h,b,t[0])['distinguishable'])

    def test_switch_alphabet(self):
        def other(g,b,t):
            return next(e for e,z in w.row(b)['code'].items() if z==t[1] and e!=w.start(b,z))
        h=replay_fixture(other)
        self.assertEqual(m.endpoint(h,1,'FXW')['route'],'recoded')
        self.assertFalse(m.chain(h,1,'FX')['exact'])
        self.assertTrue(m.chain(h,1,'FX')['functional'])

    def test_resurrection_does_not_patch_holes(self):
        h=replay_fixture(lambda g,b,t: None if g==4 else w.start(b,t[1]))
        x=m.chain(h,2,'PX')
        self.assertEqual((x['wire_break'],x['code_break'],x['blank'],x['return_at']),(4,4,4,5))
        self.assertEqual(m.pair(h,2,'P')['merge'],4)
        self.assertEqual(m.pair(h,2,'P')['resplit'],5)
        self.assertEqual(m.endpoint(h,2,'PXW')['route'],'merged')
        a,b=[h[w.key(5,2,t)] for t in ('PX','PY')]
        self.assertEqual(a['view'],b['view'])

    def test_inverted_channel_is_not_equal(self):
        h=replay_fixture(lambda g,b,t:w.start(b,'Y' if t[1]=='X' else 'X'))
        x=m.pair(h,9,'F')
        self.assertTrue(x['distinguishable'])
        self.assertFalse(x['functional'])
        self.assertEqual(m.pair_read([m.endpoint(h,9,t) for t in ('FXW','FYW')],'effect'),'reverse')

    def test_every_possible_state_and_dose(self):
        for b in w.SEEDS:
            for e in [None,*w.row(b)['code']]:
                for g,t in [(1,'FX'),(9,'PY'),(13,'FYZ'),(13,'FXW')]:
                    v=w.panel(b,g,t,e)
                    for code in ('NN',*(w.rename(b,g,x) for x in w.row(b)['code'])):
                        expr='ABCDE '+code
                        a=surface.evaluate(v,expr)
                        self.assertEqual(dict(expr=expr,**a),check.independent(expr,v))
                    for bad in ('ABCDE','ABCDE NN AB','ABCDE AA','ABCD NN','ABCDE '+v['blue'][0]):
                        self.assertEqual(surface.step(v,['try',bad])[0],'reject')

    def test_query_and_archive(self):
        with TemporaryDirectory() as tmp,redirect_stdout(io.StringIO()):
            root,gate,lab=(Path(tmp)/k for k in ('a','b','c'))
            root.mkdir()
            gate.mkdir()
            p=station.prepare(root,gate,lab,1)
            _,r,state=station.snapshot(root,p,True)
            self.assertEqual(len(r),56)
            c,name=r[0]
            entry=gate/name
            self.assertEqual(surface.submit(entry,['see']),surface.show(c['view']))
            self.assertIn('20',surface.submit(entry,['try','ABCDE NN']))
            self.assertIn('已封存',surface.submit(entry,['end','ABCDE NN']))
            h,roster,state=station.snapshot(root,p,True)
            self.assertEqual(len(h),1)
            self.assertEqual(len(state['pending']),55)
            self.assertEqual(entry.read_bytes(),station.s.CLOSED)
            self.assertFalse(station.s.database(gate,name).exists())
            k=c['id']
            q=station.s.read(root/'sealed'/k)
            self.assertIsNone(q['state'])
            q['state']='01'
            with self.assertRaises(ValueError):
                station.checked(root,c,name,q)
            with self.assertRaises(ValueError):
                station.release(root,1)

    def test_public_replay(self):
        h=replay_fixture(lambda g,b,t:w.start(b,t[1]) if g%2 else None)
        with TemporaryDirectory() as where:
            stores={}
            for a in w.STAGES:
                p=Path(where)/str(a)
                stores[a]=p
                p.mkdir()
                r={k:v for k,v in h.items() if w.stage(v['case']['gen'])==a}
                for k,v in r.items():
                    (p/(k+'.md')).write_text(pages.page(v))
                (p/'README.md').write_text(pages.index(a,r))
                self.assertEqual(pages.replay(a,stores=stores),r)
                self.assertEqual(verify.audit(a,r,stores=stores),len(r))
            path=next(stores[1].glob('02-*.md'))
            path.write_text(path.read_text()+'altered')
            with self.assertRaises(ValueError):
                pages.replay(4,stores=stores)


if __name__=='__main__':
    unittest.main()
