from collections import Counter
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from loam import book as old, check
from atlas import sites
from . import world as w, book, report, station


def synthetic():
    h={}
    for i,k in enumerate(book.CASES):
        s=book.CASES[k]['seed']
        v=k.endswith('V')
        expr=('y==3 or y==4 or y==5 or y==8 or y==9' if v else 'y==3 or y==4 or y==5 or y==9') if s<8 else (
              'x<5' if v else 'x<4' if s<16 else 'x<5 and x!=2')
        info={'seq':i+1,'end':expr,'try':['y>=0'],'see':1,'reject':0}
        h[k]=book.derive(k,info)
    return h


class LocalRemoval(unittest.TestCase):
    def test_independent_generation(self):
        self.assertEqual(len(book.CASES),48)
        for g in range(3):
            seen=set()
            rows=[c for c in w.schedule() if c['seed']//8==g]
            self.assertEqual(Counter(c['model'] for c in rows),Counter(dict.fromkeys(w.MODELS,4)))
            for s in range(8*g,8*g+8):
                a,b=(book.CASES[w.key(s,z)] for z in w.ARMS)
                self.assertEqual(a['model'],b['model'])
                old_s,step,dim,line,_=w.CASES[g]
                target,original,cut,locations=w.inputs(g)
                v,n=(set(w.check_field(c)['fruit']) for c in (a,b))
                self.assertEqual((len(v&n),len(v&locations),len(n&locations)),(17,1,0))
                self.assertEqual(len(locations-v),9)
                self.assertLessEqual(v|n,target)
                self.assertEqual({w.axis(i,dim) for i in v},{w.axis(i,dim) for i in target})
                seen.update([frozenset(v),frozenset(n)])
                if s not in (0,8):
                    continue
                k=f'{old_s+1:02}-P{step+1}'
                self.assertEqual(a['model'],old.CASES[k]['model'])
                self.assertEqual(w.check_field(a),check.rebuild(old.CASES[k],original))
                self.assertEqual(w.check_field(b),check.rebuild(old.CASES[k],cut))
            self.assertEqual(len(seen),16)

    def test_counts_and_limits(self):
        h=synthetic()
        self.assertTrue(all(r['answer']['n']==18 for r in h.values()))
        for f,n in [('nine',9),('full',1)]:
            d=report.contrast(h,range(24),f)
            self.assertEqual([d[k] for k in ['n','win','loss','tie','low','high']],[24,24,0,0,n,n])
            self.assertEqual(d['p'],2/2**24)
            d=report.contrast({},range(24),f)
            self.assertEqual((d['low'],d['high'],d['p']),(-n,n,None))
        self.assertIn('24 / 0 / 0',report.summary(h,'all'))
        del h['01-N']
        self.assertEqual(report.contrast(h,range(24),'nine')['low'],9*23/24)
        self.assertIn('缺失',report.summary(h,'group-1'))

    def test_exact_replay(self):
        h=synthetic()
        with TemporaryDirectory() as root:
            folder=Path(root)
            for k,r in h.items():
                path=book.path(k,folder)
                path.parent.mkdir(exist_ok=True)
                path.write_text(book.render(r))
            (folder/'README.md').write_text(book.index(h))
            self.assertEqual(book.replay(folder),h)
            path.write_text(path.read_text()+'extra')
            with self.assertRaises(ValueError):
                book.replay(folder)
        self.assertEqual(len(list(sites.records(h,'residue',range(24)))),96)

    def test_freeze(self):
        with TemporaryDirectory() as tmp:
            r,g,l=(Path(tmp)/a for a in ('store','gate','lab'))
            r.mkdir()
            g.mkdir()
            p=station.prepare(r,g,l)
            self.assertEqual(p,station.verify(r))
            self.assertEqual(len(station.run(r,p,limit=0)['pending']),12)
            (r/'ground'/'01-N').write_text('changed')
            with self.assertRaises(ValueError):
                station.verify(r)
