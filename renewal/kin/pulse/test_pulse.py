"""Fictitious seats only. Small witnesses are exact, without any observational input."""
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
import tempfile
import unittest

from loam import station as st
from . import check, draw, optimum, pages, station, surface, verify, world as w


class Pairing(unittest.TestCase):
    def test_draw(self):
        self.assertTrue(verify.design())
        a,z=draw.cases()[7][1],draw.cases()[8][1]
        for k in ('left','right'):
            self.assertEqual(a[k],z[k])
        self.assertNotEqual(a['code'],z['code'])
        for b in draw.GROUPS:
            p=w.pairing(b)
            self.assertEqual(p['raw']['X'],p['raw']['Y'])
            for mode in draw.MODES:
                self.assertEqual(w.view(b,mode,'X'),w.view(b,mode,'Y'))
        self.assertEqual({draw.model(b) for b in draw.GROUPS},set(draw.MODELS))

    def test_exact_cells(self):
        v=w.pairing(1)
        self.assertEqual(v['values'],[2,4,6,8,10,12,14])
        self.assertEqual(v['raw']['A'][6][2:4],[0,32])
        self.assertEqual(v['raw']['B'][6][2:4],[16,0])
        for k in ('A','B'):
            grid=v['raw'][k]
            self.assertEqual(grid,list(map(list,zip(*grid))))
            self.assertEqual(list(map(sum,grid)),[1440,4464,10800,12672,8064,2736,144])

    def test_solvers(self):
        s=optimum.plans(1)
        self.assertEqual([s[m][a]['top'] for m in 'FC' for a in 'AB'],[13568,12784,10368,9856])
        self.assertEqual(s['C']['A']['example'],s['C']['B']['example'])
        self.assertEqual(s['F']['A']['forms'],[(3,3,1,0,0,0,0)])
        self.assertEqual(optimum.limited([[4,4],[4,4]])['ways'],2)
        self.assertEqual(optimum.free([[4,4],[4,4]])['ways'],4)
        with self.assertRaises(ValueError):
            optimum.certificate([[0,1],[1,0]],(0,1))
        self.assertTrue(set(optimum.plans(7)['F']['A']['forms'])&set(optimum.plans(7)['F']['B']['forms']))
        self.assertFalse(set(optimum.plans(8)['F']['A']['forms'])&set(optimum.plans(8)['F']['B']['forms']))

    def test_infeasible(self):
        for m in 'CF':
            v=w.view(1,m,'B')
            for word in ('AB','1234567','ABCDJSQ','--','A' * 75):
                self.assertEqual(surface.step(v,['end',word])[0],'reject')
            self.assertEqual(surface.step(v,['end','aaaaaaa'])[0], 'reject' if m=='C' else 'take')
            self.assertEqual(surface.step(v,['end'])[0],'pass')
            self.assertEqual(surface.step(v,['try','abcdefg'])[0],'try')

    def test_local_archive(self):
        with tempfile.TemporaryDirectory() as tmp,redirect_stdout(StringIO()):
            temp=Path(tmp).resolve()
            root,gate,lab,pub=[temp/k for k in ('root','gate','lab','pub')]
            for p in (root,gate,pub):
                p.mkdir()
            plan=station.prepare(root,gate,lab)
            z,roster,status=station.snapshot(root,plan,write=True)
            self.assertEqual((z,status['complete'],len(roster)),({},False,80))
            for c,n in roster:
                v=c['view']
                word=v['ports']
                self.assertEqual(surface.submit(gate/n,['see']),surface.show(v))
                self.assertIn('未封存',surface.submit(gate/n,['end','bad!']))
                self.assertEqual(surface.evaluate(v,word),{k:x for k,x in
                    check.independent(word,v).items() if k!='expr'})
                self.assertIn('得分',surface.submit(gate/n,['try',word]))
                choice=['end',word] if c['block']!=1 else ['end']
                self.assertIn('已封存',surface.submit(gate/n,choice))
            h,_,status=station.snapshot(root,plan,write=True)
            self.assertTrue(status['complete'])
            self.assertEqual(station.snapshot(root,station.verify(root))[0],h)
            self.assertTrue(all((gate/k).read_bytes()==st.CLOSED for c,k in roster))
            self.assertFalse(list(gate.glob('*.sqlite')))
            for k,z in h.items():
                (pub/(k+'.md')).write_text(pages.page(z))
            (pub/'README.md').write_text(pages.index(h))
            self.assertEqual(pages.replay(pub),h)
            self.assertEqual(verify.audit(h)['tries'],80)
            (pub/'README.md').write_text('changed')
            with self.assertRaises(ValueError):
                pages.replay(pub)


if __name__=='__main__':
    unittest.main()
