import unittest
from . import book,report


class Analysis(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.h={}
        for k,c in book.CASES.items():
            f='(x+2*y)%5==0'
            e={'T':f"(x+2*y)%5=={c['dx']}",'H':None,'K':None,'S':None}.get(c['arm'],f)
            cls.h[k]=book.derive(k,{'seq':len(cls.h)+1,'end':e,'try':[f],'see':1,'reject':0})

    def test_arms_and_comparisons(self):
        a,b,c=[book.pair(self.h,x,y,k) for x,y,k,_ in report.COMPARISONS]
        self.assertEqual(a['mean'],2)
        self.assertEqual(b['win'],24)
        self.assertEqual(c['tie'],24)
        self.assertIsNone(c['p'])
        self.assertEqual(report.identify(self.h['01-A'])['inside'],2)
        self.assertEqual(report.identify(self.h['01-T'])['inside'],2)
        self.assertEqual(report.identify(self.h['01-E'])['inside'],6)
        self.assertEqual(report.identify(self.h['01-H'])['dropped'],1)
        self.assertEqual(report.title('all'),'全部 24 份天气')

    def test_reports(self):
        self.assertIn('144 位实访者',report.summary(self.h,'all'))
        self.assertIn('48 位实访者',report.summary(self.h,'group-2'))
        subset=dict(self.h)
        del subset['16-H']
        with self.assertRaises(ValueError):
            report.summary(subset,'group-2')
