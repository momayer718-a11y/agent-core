import io
from contextlib import redirect_stdout
from collections import Counter
from tempfile import TemporaryDirectory
from pathlib import Path
import unittest
from loam import surface,world as parent,station as common
from . import station,book,world as w,diagnostic


class Sites(unittest.TestCase):
    def test_study_design(self):
        cases=list(w.schedule())
        self.assertEqual(len(cases),144)
        self.assertEqual(len(set(c['id'] for c in cases)),144)
        self.assertEqual(Counter(c['model'] for c in cases),dict.fromkeys(parent.MODELS,36))
        self.assertEqual(Counter(w.condition(i)[2] for i in range(24)),dict.fromkeys(range(1,5),6))
        self.assertEqual(set(Counter(w.condition(i)[:2] for i in range(24)).values()),{3})
        for c in cases:
            self.assertEqual(w.view(c),w.check_field(c))
            self.assertEqual(set(w.view(c)),{'fruit','cost'})

    def test_only_one_substrate(self):
        f,h,e=w.source()
        for i in range(24):
            z={a:set(w.field(i,a)) for a in w.ARMS}
            self.assertEqual(z['T'],w.shift(z['A'],w.condition(i)[2]))
            self.assertFalse(z['T']&f)
            self.assertTrue(z['A']<=f)
            self.assertEqual(z['H']&f,h)
            self.assertEqual(z['E']&f,e)
            self.assertEqual(len(z['K']&f),6)
            self.assertTrue((z['K']&f)<=e)
            self.assertEqual(z['K']-f,z['H']-f)
            self.assertTrue((z['E']-f)<=(z['H']-f))
            self.assertEqual(z['S'],set(w.weather(i)[:18]))

    def test_diagnostic(self):
        self.assertEqual(len(diagnostic.BANK),384)
        self.assertEqual(len(set(diagnostic.BANK)),364)
        self.assertTrue(max(map(len, diagnostic.BANK))<=50)
        for (a,cost),r in diagnostic.totals().items():
            self.assertEqual(r['n'],12)
            self.assertEqual(r['only_best'],12 if a in ('A','T','E') else 0)

    def test_reconstruction(self):
        f,_,_=w.source()
        self.assertTrue(book.detect('(x+2*y)%5==0',f,f)['full'])
        a=book.derive('01-A',{'seq':1,'see':1,'reject':0,'try':[],'end':'(x+2*y)%5==0 and x*y!=48'})
        self.assertTrue(a['original']['part'])
        self.assertFalse(a['original']['full'])
        self.assertFalse(a['shifted']['found'])
        self.assertEqual(a['case']['dx'],1)
        with self.assertRaises(ValueError):
            book.derive('01-A',dict(a['info'],end='x>=0'))
        with self.assertRaises(ValueError):
            book.derive('01-A',dict(a['info'],end='private'))

    def test_dry_run(self):
        with TemporaryDirectory() as d,redirect_stdout(io.StringIO()):
            base=Path(d)
            r,g,l,p=[base/z for z in ('run','entries','lab','public')]
            r.mkdir()
            g.mkdir()
            p.mkdir()
            plan=station.prepare(r,g,l)
            self.assertEqual(plan,station.verify(r))
            for _ in range(12):
                q=station.run(r,plan,0)
                for k,m,n in q['pending']:
                    self.assertEqual(n,0)
                    self.assertIn('采集盘',surface.submit(g/k,['see']))
                    self.assertIn('已封存',surface.submit(g/k,['end','x==2']))
            self.assertEqual(station.run(r,plan,0)['sealed'],144)
            self.assertFalse(list(g.glob('*.sqlite')))
            h={}
            for c in plan['rows']:
                k=c['id']
                seal=common.read(r/'sealed'/k)
                log=book.public_log(seal['row'],seal['seq'])
                r1=book.derive(k,log)
                book.verify_private(seal['row'],r1)
                dest=book.path(k,p)
                dest.parent.mkdir(exist_ok=True)
                dest.write_text(book.render(r1))
                h[k]=r1
            (p/'README.md').write_text(book.index(h))
            self.assertEqual(book.replay(p),h)
            self.assertEqual(book.pair(h,'K','H','found')['tie'],24)
            dest.write_text('damaged'+dest.read_text())
            with self.assertRaises(ValueError):
                book.replay(p)
            (r/'ground'/'01-A').write_text('{}')
            with self.assertRaises(ValueError):
                station.verify(r)


if __name__=='__main__':
    unittest.main()
