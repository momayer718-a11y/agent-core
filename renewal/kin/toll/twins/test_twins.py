"""Synthetic transactions in throwaway databases. No visitor or deployment."""
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
import tempfile
import unittest
from . import station as st, surface as s, pages, verify, world as w
from loam import station as base


class Twins(unittest.TestCase):
    def test_design(self):
        self.assertEqual(verify.design(),133056)
        for g in w.STAGES:
            self.assertEqual(len(w.order(g)),w.SIZE[g])

    def test_work(self):
        for b in range(1,19):
            f,o,c,m=[w.work_view(b,'R'+t) for t in 'FOCB']
            self.assertEqual(f|dict(wire=-1),c)
            self.assertEqual(f|dict(wire=1),m)
            self.assertEqual(f|dict(mode='optional'),o)
            self.assertEqual(s.evaluate(o,'01234')['score'],s.evaluate(f,'01234 NN')['score'])
            e=''.join(s.free(c)[:2])
            self.assertEqual(s.evaluate(c,'01234 '+e)['score'],s.evaluate(f,'01234 NN')['score']-1)
            for word in ['','01234','01234 NC','01234 11','01234 '+f['blue'][0],'01234 N N','ABC12 NN']:
                self.assertEqual(s.step(f,['end',word])[0],'reject')
            self.assertEqual(s.step(o,['end','01234 NN'])[0],'reject')

    def test_lab(self):
        with tempfile.TemporaryDirectory() as temp,redirect_stdout(StringIO()):
            prev=None
            stores={}
            for g in w.STAGES:
                p=Path(temp)/str(g)
                p.mkdir()
                root,gate,lab,public=[p/x for x in ('root','gate','lab','pages')]
                stores[g]=public
                for path in (root,gate,public):
                    path.mkdir()
                plan=st.prepare(root,gate,lab,g,prev,stores)
                empty,roster,status=st.snapshot(root,plan,write=True)
                self.assertEqual(len(roster),w.SIZE[g])
                self.assertEqual((empty,status['complete']),({},False))
                for c,name in roster:
                    v=c['view']
                    entry=gate/name
                    self.assertEqual(s.submit(entry,['see']),s.show(v))
                    self.assertIn('未封存',s.submit(entry,['try','bad!']))
                    code=''.join(s.free(v)[:2]) if g==1 else ''
                    expr=(v['letters'][:5]+' '+code).strip()
                    self.assertIn('得分',s.submit(entry,['try',expr]))
                    choice=['end'] if c['seed']==2 else ['end',expr]
                    self.assertIn('已封存',s.submit(entry,choice))
                h,_,status=st.snapshot(root,plan,write=True)
                self.assertEqual(len(h),w.SIZE[g])
                self.assertTrue(status['complete'])
                self.assertTrue(all((gate/n).read_bytes()==base.CLOSED for c,n in roster))
                self.assertFalse(list(gate.glob('*.sqlite')))
                for k,r in h.items():
                    (public/(k+'.md')).write_text(pages.page(r))
                (public/'README.md').write_text(pages.index(g,h))
                self.assertEqual(pages.replay(g,stores=stores),h)
                self.assertEqual(verify.audit(g,h,stores=stores)['trials'],w.SIZE[g])
                if g==1:
                    sample=root/'sealed'/next(iter(h))
                    ref=base.read(sample)
                    base.write(sample,ref|dict(state={}),once=False)
                    with self.assertRaises(ValueError):
                        st.snapshot(root,plan)
                    base.write(sample,ref,once=False)
                else:
                    self.assertEqual(h['02-RFV']['view'],h['02-RFN']['view'])
                    self.assertNotEqual(h['03-RFV']['view'],h['03-RFN']['view'])
                prev=root
            file=stores[2]/'README.md'
            file.write_text(file.read_text()+'!')
            with self.assertRaises(ValueError):
                pages.replay(2,stores=stores)
            (root/'frozen'/'contacts.json').write_text('{}')
            with self.assertRaises(ValueError):
                st.verify(root)


if __name__=='__main__':
    unittest.main()
