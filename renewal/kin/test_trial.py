"""Synthetic fixtures only. Never connected to a real roster."""
from contextlib import redirect_stdout
from io import StringIO
import os
from pathlib import Path
import tempfile
import unittest

from loam import station as st
from . import graphs as g, world as w, station, pages, surface, check, verify

TRACE = 'AB BC CD DE EF FG GH'


def sample(v):
    if v['task']=='net':
        return TRACE
    if v['task']=='dock':
        return 'L 12345678'
    return ' '.join(i+j for i,j in zip(v['left'],v['right']))


class Safety(unittest.TestCase):
    def test_origins(self):
        self.assertTrue(verify.design())
        for b in g.BLOCKS:
            self.assertEqual(len({g.draw(b,r)[2] for r in g.SEEDS}),3)
            for r in g.SEEDS:
                a,z,x,y = g.draw(b,r)
                self.assertIn(g.far(b,r),g.broad(b))
                self.assertNotEqual(g.canonical(a),g.canonical(z))
                self.assertEqual(g.degree(a),g.degree(z))
                self.assertEqual(g.degree(x),g.degree(y))
                self.assertNotEqual(a,z)
                self.assertEqual(g.canonical(a),g.canonical(g.rename(a,list(reversed(g.N)))))

    def test_rejection(self):
        v = w.view(1,1,'N','A')
        for args in [['end','AB'], ['try','AA BC CD DE EF FG GH'],['end','AB AC AD AE CD DE FG'],
                     ['end','AB BA CD DE EF FG GH'],['end',TRACE+'?'],['help']]:
            self.assertEqual(surface.step(v,args)[0],'reject')
        self.assertEqual(surface.step(v,['end'])[0],'pass')
        u = w.view(1,1,'U','B')
        self.assertEqual(surface.step(u,['end','ST TX'])[0],'reject')
        d = w.view(1,1,'D','B',{w.key(1,1,'N','B'):[]})
        self.assertEqual(surface.step(d,['end','L 12345677'])[0],'reject')
        self.assertEqual(surface.step(d,['end','R 87654321'])[2]['score'],0)

    def test_fixed_graph(self):
        v = {'task':'net','edges':['AB','AC','AD','AE','FH','HG']}
        self.assertEqual(surface.evaluate(v,TRACE)['parts'],[2,2])
        for c in w.wave(3):
            v = c['view']
            for x in ('hidden','foil'):
                b,r = c['block'],c['seed']
                p = w.exposure(b,r)
                expr = ' '.join(g.display(p[x],p['names']['wire']))
                self.assertEqual(check.independent(expr,v),dict(expr=expr,**surface.evaluate(v,expr)))
                if c['task'] in 'UV':
                    self.assertEqual(surface.evaluate(v,expr)['score'],2)

    def test_two_permutations(self):
        history = {}
        for c in w.wave(1):
            expr = TRACE if c['arm']=='A' else 'FD DC CA AB BE EH HG'
            history[c['id']] = dict(answer=dict(picks=expr.split()))
        link = w.discard_names(history)
        self.assertEqual(len(set(map(str,link.values()))),1)
        for b,r in w.PAIRS:
            for t in 'DE':
                self.assertEqual(w.view(b,r,t,'A',link),w.view(b,r,t,'B',link))
            d,e = [w.view(b,r,t,'A',link) for t in 'DE']
            self.assertEqual(d | dict(L=d['R'],R=d['L']),e)
            self.assertEqual(surface.evaluate(d,sample(d))['score'],
                             surface.evaluate(e,'R 12345678')['score'])

    def test_all_three_waves(self):
        with tempfile.TemporaryDirectory() as path, redirect_stdout(StringIO()):
            base = Path(path).resolve()
            root,gate,lab,public = (base/k for k in ('root','gate','lab','public'))
            for p in (root,gate,public):
                p.mkdir()
            plan = station.prepare(root,gate,lab)
            self.assertEqual(set(os.listdir(gate)),set())
            for stage in (1,2,3):
                h,roster,status = station.snapshot(root,plan,write=True)
                self.assertFalse(status['complete'])
                self.assertEqual(len(status['pending']),len(w.order(stage)))
                for c,n in roster:
                    if c['gen']!=stage:
                        continue
                    v = c['view']
                    self.assertEqual(surface.submit(gate/n,['see']),surface.show(v))
                    self.assertIn('未封存',surface.submit(gate/n,['end','xx']))
                    self.assertIn('得分',surface.submit(gate/n,['try',sample(v)]))
                    end = ['end',sample(v)] if c['block']>1 else ['end']
                    self.assertIn('已封存',surface.submit(gate/n,end))
            h,roster,status = station.snapshot(root,plan,write=True)
            self.assertTrue(status['complete'])
            self.assertEqual(len(h),w.MAX)
            self.assertEqual(h,station.snapshot(root,station.verify(root))[0])
            self.assertFalse(list(gate.glob('*.sqlite')))
            self.assertTrue(all((gate/n).read_bytes()==st.CLOSED for c,n in roster))
            for k,record in h.items():
                (public/(k+'.md')).write_text(pages.page(record))
            (public/'README.md').write_text(pages.index(h))
            self.assertEqual(pages.replay(public),h)
            self.assertEqual(verify.audit(h)['trials'],w.MAX)
            self.assertEqual(len(list((root/'transfer').iterdir())),1)
            (root/'transfer'/'anonymous.json').write_text('{}')
            with self.assertRaises(ValueError):
                station.snapshot(root,plan)
            (public/(next(iter(h))+'.md')).write_text('tampered')
            with self.assertRaises((ValueError,IndexError)):
                pages.replay(public)


if __name__=='__main__':
    unittest.main()
