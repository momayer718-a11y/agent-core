import unittest
from . import book,report
from .test_study import fixture


class Report(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        initial=fixture()
        cls.h={}
        for k,c in book.CASES.items():
            e=None if c['gen']==1 or c['arm']=='O' else '(x+2*y)%5=='+str(c['dx'] if c['arm']=='T' else 0)
            t=[] if k!='01-A1' else ['(x+2*y)%5==0']
            log=dict(seq=len(cls.h)+1,see=1,end=e,**{'try':t,'reject':0})
            cls.h[k]=book.derive(k,log,cls.h,initial)

    def test_gap_requires_no_trial(self):
        self.assertTrue(report.detect_gap(self.h,1,'A')['gap'])
        self.assertFalse(report.detect_gap(self.h,0,'A')['gap'])
        self.assertEqual(report.class_pairs(self.h,range(24)),[(1,1,0,0)]*24)
        self.assertIn('均找对 24 对',report.summary(self.h,'all'))
        self.assertIn('48 个新会话',report.summary(self.h,'group-3'))

    def test_detect_wrong_control(self):
        h=dict(self.h)
        h['02-O1']=dict(h['02-O1'],replaced=5)
        with self.assertRaises(ValueError):
            report.summary(h,'group-1')
        del h['02-O1']
        with self.assertRaises(ValueError):
            report.summary(h,'group-1')
