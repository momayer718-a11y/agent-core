"""Synthetic transactions in throwaway databases. No visitor or deployment."""
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
import tempfile
import unittest
from . import station as st, surface as s, pages, verify, world as w
from loam import station as base


class Toll(unittest.TestCase):
    def test_offers(self):
        self.assertEqual(verify.design(),45360)
        for g in w.STAGES:
            self.assertEqual(len(w.order(g)),w.SIZE[g])
        for b in w.SEEDS:
            for a in 'AB':
                self.assertEqual(w.panel_one(b,'K',a)|dict(reference=''),w.panel_one(b,'O',a))
                views=[w.panel_one(b,k,a) for k in 'CFR']
                self.assertEqual(views[0]|dict(options={}),views[2]|dict(options={}))
                self.assertEqual(views[1]|dict(options={}),views[2]|dict(options={}))

    def test_coupon(self):
        for b in w.SEEDS:
            for a in 'AB':
                l=w.layout(b)
                goal=w.displayed(b,1,w.target(b,a))
                for k in 'CFR':
                    v=w.panel_one(b,k,a)
                    for m in v['order']:
                        val=s.evaluate(v,goal+' '+m)
                        self.assertEqual(val['score'],94-int((k=='C' and l['mode']==m)
                                                            or (k=='R' and l['mode']!=m)))
                    for expr in ['ABCDE','XYZ','ABCDE XX','ABCDE Z','AAAAA X','0ABCD X']:
                        self.assertEqual(s.step(v,['end',expr])[0],'reject')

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
                    mode=v.get('order','')
                    expr=(v['letters'][:5]+' '+mode[:1]).strip()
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
                prev=root
            file=stores[3]/'README.md'
            file.write_text(file.read_text()+'!')
            with self.assertRaises(ValueError):
                pages.replay(3,stores=stores)
            (root/'frozen'/'contacts.json').write_text('{}')
            with self.assertRaises(ValueError):
                st.verify(root)


if __name__=='__main__':
    unittest.main()
