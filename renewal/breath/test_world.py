"""Isolated fixtures only. No live visit or desktop tool is called here."""
from contextlib import redirect_stdout
import io
import json
from pathlib import Path
import tempfile
import unittest
from loam import station as s
from . import world as w, pages, station, surface, check


class WorldTest(unittest.TestCase):
    def test_founders_and_capacity(self):
        old = w.founders()
        self.assertEqual((len(old['A']),len(old['B'])),(50,70))
        self.assertEqual(old['A']^old['B'],w.T)
        for h in (10,14):
            v = dict(height=h, fruit=list(range(18)))
            y = f'y<{h//2}'
            self.assertEqual(len(surface.select(y,h)),5*h)
            self.assertEqual(surface.step(v,['end',y])[0],'take')
            self.assertEqual(surface.step(v,['end',y+' or x==0'])[0],'reject')
            self.assertEqual(surface.step(v,['end','__invalid__'])[0],'reject')
            self.assertNotIn('代',surface.show(v))
            self.assertIn(f'最多采 {h*5} 格',surface.show(v))
            self.assertEqual(len(surface.show(v).splitlines()),3+h+5)

    def test_extrapolation_not_new_action(self):
        c = dict(view=dict(height=10,fruit=list(range(18))))
        def show(code):
            t = w.derive(c, {'seq':1,'see':1,'reject':0,'try':[], 'end':code})
            return pages.extrapolate(t)[0]
        self.assertEqual(show(None),'放弃')
        self.assertEqual(show('y<5 or y>=10'),'超量')
        self.assertEqual(show('1//(10-y)'),'无定义')
        self.assertEqual(show('y%6<2 or y==3'),'可用')

    def test_only_one_layer_is_changed(self):
        self.assertEqual((w.HERE/'orders.json').read_text(),surface.dump(w.parameters())+'\n')
        self.assertEqual(len(w.wave(1)),16)
        for b in w.BLOCKS:
            a,z = [set(w.plate(b,1,t,None,None)['fruit']) for t in w.FIRST]
            self.assertEqual(a-z,a&w.T)
            self.assertFalse(z&w.T)
            i = {f'{b}-A':list(range(50)),f'{b}-B':list(range(50,100))}
            o = {f'{b}-A':list(range(120,140)),f'{b}-B':list(range(100,120))}
            for label in w.LAST:
                v = w.plate(b,5,label,i,o)
                self.assertEqual(len(v['fruit']),18)
                used=set(i.get(f'{b}-'+label[0],[]))|set(o.get(f'{b}-'+label[1],[]))
                self.assertFalse(used.intersection(v['fruit']))
                if label[1]=='S':
                    self.assertTrue(set(v['fruit'])<=w.SMALL)
            self.assertEqual(w.plate(b,5,'BA',i,o), w.plate(b,5,'BB',i,{f'{b}-B':o[f'{b}-A']}))
            self.assertEqual(w.plate(b,5,'B0',i,None),w.plate(b,5,'B0',i,o))
        with self.assertRaises(ValueError):
            w.wave(3,{},{})

    def test_erasure_and_independent_calibration(self):
        h = {}
        for g in w.STAGES:
            records = w.rebuild(g,h)
            if g in (2,3,4):
                self.assertEqual(len(records),8)
                self.assertTrue(all(c['tags']==['A','B'] for c in records))
            for c in records:
                h[c['id']] = w.derive(c,{'seq':len(h)+1,'try':[], 'end':None, 'see':1,'reject':0})
        for b in w.BLOCKS:
            a,z = [w.route(h,b,5,t) for t in ('00','00r')]
            self.assertEqual(a['view'],z['view'])
            self.assertNotEqual(a['case']['id'],z['case']['id'])
            self.assertIs(w.route(h,b,5,'A0'), w.route(h,b,5,'B0'))
        self.assertEqual(sum(len(t['case']['tags']) for t in h.values()),160)

    def test_private_gate_with_outer_store_absent_during_shrink(self):
        with tempfile.TemporaryDirectory() as folder, redirect_stdout(io.StringIO()):
            root,gate,lab = [Path(folder)/s for s in ('vault','gate','lab')]
            root.mkdir()
            gate.mkdir()
            plan = station.prepare(root,gate,lab)
            store = root/'transfer'/'exterior.json'
            for j in w.STAGES:
                if j==5:
                    store.write_bytes(saved)
                previous,roster,status = station.snapshot(root,plan,write=True)
                if j in (3,4):
                    self.assertFalse(store.exists())
                if j==2:
                    saved = store.read_bytes()
                    self.assertTrue(any(json.loads(saved).values()))
                    store.unlink()
                for token,_,n in status['pending']:
                    self.assertEqual(n,0)
                    surface.submit(gate/token,['see'])
                    self.assertIn('已封存',surface.submit(gate/token,['end','y%2']))
            h,roster,status = station.snapshot(root,plan,write=True)
            self.assertTrue(status['complete'])
            self.assertEqual(station.snapshot(root,station.verify(root))[0],h)
            self.assertEqual({p.read_bytes() for p in gate.iterdir()},{s.CLOSED})
            store.write_text('{}')
            with self.assertRaisesRegex(ValueError,'exterior'):
                station.snapshot(root,plan)
