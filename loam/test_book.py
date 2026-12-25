from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from . import book as b, check, world


class Book(TestCase):
    def test_all_arms_public_replay(self):
        h={}
        with TemporaryDirectory() as tmp:
            base=Path(tmp)
            for k,c in b.CASES.items():
                if c['seed']!=2:
                    continue
                end = ('x<5' if not c['gen'] or c['arm']=='P' or
                       c['arm']=='D' and c['gen']%2==0 else
                       'x>=5' if c['arm']=='D' else None)
                d=dict(seq=len(h)+1, end=end, see=1,reject=0, **{'try':['y==0']})
                r=b.derive(k,d,h)
                h[k]=r
                f=b.path(k,base)
                f.parent.mkdir(exist_ok=True)
                f.write_text(b.render(r))
            (base/'README.md').write_text(b.index(h))
            self.assertEqual(b.replay(base),h)
            self.assertTrue(h['03-D2']['with_observed_gap'])
            self.assertTrue(h['03-D1']['complement'])
            self.assertFalse(h['03-S2']['same'])
            self.assertFalse(h['03-P2']['with_observed_gap'])
            f.write_text('tamper\n'+f.read_text())
            with self.assertRaises(ValueError):
                b.replay(base)

    def test_invalid_free_text_never_rendered(self):
        d=dict(seq=1,end='not_a_cell',see=1,reject=0,**{'try':[]})
        with self.assertRaises(ValueError):
            b.derive('01-F0',d,{})
        for k in ('question','operator','history','path'):
            with self.assertRaises(ValueError):
                b.derive('01-F0',dict(d,end='x<5',**{k:'extra'}),{})

    def test_matching_probe_blocks_gap(self):
        h={}
        for j,expr in enumerate(('x<5','x>=5','x<5')):
            k=world.key(10,j,'D' if j else 'F')
            d=dict(seq=j+1,end=expr,see=1,reject=0,**{'try':['4>=x']})
            h[k]=b.derive(k,d,h)
        self.assertTrue(h[k]['same'])
        self.assertFalse(h[k]['with_observed_gap'])
