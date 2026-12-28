import unittest
from . import sites
from loam import book


class GridCatalogue(unittest.TestCase):
    def test_reversal(self):
        for cases in ([],[0],[99],list(range(100)),[22,43,78]):
            self.assertEqual(sites.unpack(sites.mask(cases)),cases)
        with self.assertRaises(ValueError):
            sites.mask([100])
        with self.assertRaises(ValueError):
            sites.unpack('x'*25)

    def test_trial_order(self):
        h={}
        for k,c in book.CASES.items():
            if c['seed']<8:
                entry={'seq':len(h)+1,'see':1,'reject':0,'try':['1','x<5'],'end':None if c['arm']=='D' else 'x < 5'}
                h[k]=book.derive(k,entry,h)
        rows=list(sites.records(h,'loam',range(8)))
        stats=sites.stats(rows)
        self.assertEqual((stats['visits'],stats['over'],stats['pass']),(136,136,32))
        self.assertEqual(stats['spellings'],3)
        self.assertEqual(stats['shapes'],1)
        self.assertEqual(len(sites.stage('loam-2',rows)[0].splitlines()),408)
