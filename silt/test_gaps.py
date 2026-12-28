import unittest

from canopy import book as parent
from . import book, gaps, world as w


def history(take):
    old,h={},{}
    for k,c in parent.CASES.items():
        if c['arm'] in 'AT':
            x=c['dx'] if c['arm']=='T' else 0
            old[k]=parent.derive(k,{'seq':len(old)+1,'end':f'(x+2*y)%5=={x}' if take else None,
                                    'try':[],'reject':0,'see':1})
    init=w.openings(old)
    for k,c in book.CASES.items():
        x=c['dx'] if c['arm']=='T' else 0
        h[k]=book.derive(k,{'seq':len(h)+1,'end':f'(x+2*y)%5=={x}' if take else None,
                            'try':[],'reject':0,'see':1},h,init)
    return old,h


class Missing(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.old,cls.h=history(True)

    def test_all(self):
        rows=gaps.extract(self.old,self.h)
        self.assertEqual(len(rows),96)
        self.assertEqual(len({(r['seed'],r['raw']) for r in rows}),48)
        self.assertTrue(all(r['bits'][0] and r['bits'][2] and r['bits'][4] for r in rows))
        self.assertTrue(all(not r['harvest'] and not any(r['keep']) for r in rows))
        self.assertEqual(sum(r['chain'] for r in rows),gaps.counts(rows)[5])
        self.assertEqual(gaps.report(self.old,self.h).count('](../../canopy/live/'),96)

    def test_absent(self):
        old,h=history(False)
        rows=gaps.extract(old,h)
        self.assertTrue(all(r['bits'][1::2]==r['keep']==r['rain'] for r in rows))
        self.assertTrue(all(r['harvest']==r['rain'][0] for r in rows))
        self.assertEqual(gaps.counts(rows)[2:6],[0]*4)
        self.assertEqual(gaps.counts(rows)[-1],0)

    def test_errors(self):
        with self.assertRaises(ValueError):
            gaps.site(self.old,self.h,0,'O')
        h=dict(self.h)
        h['01-T1']=dict(h['01-T1'],view={'fruit':[]})
        with self.assertRaises(ValueError):
            gaps.extract(self.old,h)
        with self.assertRaises(ValueError):
            gaps.extract(self.old,self.h,[1,1])

    def test_separate_local_effects(self):
        r={'bits':[True]*5,'necessary':False}
        late={'bits':[False,False,True,True,True],'keep':[False,False],'necessary':False}
        same=dict(late,keep=[False,True])
        self.assertEqual(gaps.counts([r,late,same]),[3,1,1,1,1,0,2,1])
