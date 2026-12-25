from unittest import TestCase
from . import book,report,traces,world


class Report(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data={}
        for k,c in book.CASES.items():
            expr='x<5'
            if c['arm']=='D' and c['gen']%2:
                expr='x>=5'
            if c['arm']=='S':
                expr=None
            if c['arm']=='P' and c['gen']==1:
                expr='x<5 and y<2'
            rec={'seq':len(cls.data)+1,'end':expr,'try':[],'see':1,'reject':0}
            cls.data[k]=book.derive(k,rec,cls.data)

    def test_complete_and_partial(self):
        first=report.summary(self.data,'group-1')
        self.assertIn('8 个首代',first)
        self.assertIn('上代有同形子式',first)
        self.assertIn('未检出同形子式',first)
        self.assertIn('仅片段',first)
        self.assertIn('24 个种子',report.summary(self.data,'holdout'))
        damaged=dict(self.data)
        del damaged['01-S4']
        with self.assertRaises(ValueError):
            report.summary(damaged,'all')

    def test_gaps(self):
        d=traces.features(self.data)
        self.assertEqual(traces.primary(d)[0]['tie'],32)
        self.assertEqual(traces.primary(d)[1]['win'],32)
        self.assertEqual(traces.additional(d)[0]['win'],24)
        self.assertTrue(traces.cycles(d,0,'D')['alternation'])
        self.assertFalse(report.without_piece(self.data['01-P1'],traces.LEFT))
        self.assertTrue(report.without_piece(self.data['01-D1'],traces.LEFT))
