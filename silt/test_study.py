from collections import Counter
from contextlib import redirect_stdout
from fractions import Fraction
import io
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from loam import surface,station as common
from canopy import world as prior
from . import world as w, station, book


class NeverRead:
    def __iter__(self):
        raise AssertionError('erased predecessor accessed')

    def __getitem__(self,key):
        raise AssertionError('erased predecessor fetched')


def fixture():
    return {prior.key(s,a):sorted(book.targets(s)[i])
            for s in range(24) for i,a in enumerate('AT')}


class Relay(unittest.TestCase):
    def test_design(self):
        cases=list(w.schedule())
        self.assertEqual(len(cases),144)
        self.assertEqual(len({c['id'] for c in cases}),144)
        self.assertEqual(Counter(c['model'] for c in cases),dict.fromkeys(w.MODELS,36))
        counts=Counter((c['model'],c['cost'],c['gen'],c['arm']) for c in cases)
        self.assertEqual(set(counts.values()),{3})
        for c in cases:
            self.assertEqual(c['model'],w.MODELS[(c['seed']%4+c['gen'])%4])
            if c['parent']:
                p=book.CASES[c['parent']]
                self.assertLess(p['pos'],c['pos'])
                self.assertEqual((p['arm'],p['seed']),(c['arm'],c['seed']))
                self.assertNotEqual(c['model'],p['model'])
                self.assertNotEqual(c['cost'],p['cost'])

    def test_erase_and_restore(self):
        for s in range(24):
            c=book.CASES[w.key(s,'O',1)]
            self.assertEqual(w.incoming(c,{},NeverRead()),())
            baseline=w.check_field(c,NeverRead())
            self.assertEqual(surface.show(baseline),surface.show(w.view(c,set(range(50)))))
            self.assertEqual(set(baseline),{'cost','fruit'})
            self.assertEqual(baseline['fruit'],sorted(w.rain(s,1)[:18]))
            c=book.CASES[w.key(s,'O',2)]
            for a in w.ARMS:
                d=book.CASES[w.key(s,a,2)]
                for before in ([],[2],list(range(20)),list(range(1,100,2))):
                    self.assertEqual(w.check_field(c,before),w.check_field(d,before))
            self.assertNotEqual(w.view(c,range(50)),w.view(c,range(50,100)))

    def test_observer(self):
        f,t=book.targets(0)
        self.assertEqual(book.blank(t,set(),f,t),-1)
        self.assertIsNone(book.blank(t,t,f,t))
        self.assertEqual(book.blank(set(sorted(f)[:10]),set(),f,t),Fraction(1,2))
        initial=fixture()
        h={}
        for c in w.schedule():
            s,k=c['seed'],c['id']
            expr={'A':'(x+2*y)%5==0','T':f"(x+2*y)%5=={c['dx']}",'O':None}[c['arm']]
            log=dict(seq=len(h)+1,see=1,end=expr,**{'try':[],'reject':0})
            h[k]=book.derive(k,log,h,initial)
        self.assertEqual(book.compare(h,'contrast')['mean'],40)
        self.assertEqual(book.compare(h,'whole')['mean'],2)
        self.assertEqual(book.compare(h)['win'],24)
        self.assertTrue(all(h[w.key(s,'O',1)]['replaced']==0 for s in range(24)))
        self.assertEqual(book.compare({})['missing'],24)
        self.assertIsNone(book.compare({})['p'])
        with self.assertRaises(ValueError):
            book.derive('01-A2',h['01-A2']['info'],{},initial)

    def test_transaction_and_rebuild(self):
        initial=fixture()
        with TemporaryDirectory() as tmp, patch.object(station,'parents',return_value=initial), redirect_stdout(io.StringIO()):
            r,g,l,p=(Path(tmp)/x for x in 'rglp')
            r.mkdir()
            g.mkdir()
            p.mkdir()
            plan=station.prepare(r,g,l)
            self.assertEqual(plan,station.verify(r))
            for wave in range(6):
                q=station.run(r,plan,0)
                self.assertEqual(q['sealed'],24*wave)
                self.assertEqual(len(q['pending']),24)
                for j,(name,m,n) in enumerate(q['pending']):
                    self.assertEqual(n,0)
                    self.assertIn('采集盘',surface.submit(g/name,['see']))
                    if j%2:
                        surface.submit(g/name,['try','x+y==5'])
                    args=['end','x==y'] if j%3 else ['end']
                    self.assertIn('已封存',surface.submit(g/name,args))
            self.assertEqual(station.run(r,plan,0)['sealed'],144)
            self.assertFalse(list(g.glob('*.sqlite')))
            h={}
            for c in plan['rows']:
                k=c['id']
                z=common.read(r/'sealed'/k)
                row=z['row']
                obs=book.derive(k,book.public_log(row,z['seq']),h,initial)
                self.assertEqual(obs['view'],common.read(r/'ground'/k))
                book.verify_private(row,obs)
                dest=book.path(k,p)
                dest.parent.mkdir(exist_ok=True)
                dest.write_text(book.render(obs))
                h[k]=obs
            (p/'README.md').write_text(book.index(h))
            self.assertEqual(book.replay(p,initial=initial),h)
            dest.write_text('changed'+dest.read_text())
            with self.assertRaises(ValueError):
                book.replay(p,initial=initial)
            (r/'frozen'/'openings.json').write_text('{}')
            with self.assertRaises(ValueError):
                station.verify(r)


if __name__=='__main__':
    unittest.main()
