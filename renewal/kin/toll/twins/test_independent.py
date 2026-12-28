"""Use synthetic visits only, recompute all public fields through plain text."""
import unittest
from . import test_work as tw, test_successors as ts, pages, successors as sc
from . import independent as iv, prediction as pr


class Independent(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.groups=iv.source('origins.json')
        cls.orders=iv.source('orders.json')
        cls.h,cls.k=ts.simulated()

    def decode(self,k,record,g,prev,text=None):
        return iv.decode(text or pages.page(record),self.groups,k,g,record['case']['model'],prev)

    def test_visits(self):
        a={k:self.decode(k,v,1,{}) for k,v in self.h.items()}
        b={k:self.decode(k,v,2,a) for k,v in self.k.items()}
        first=iv.first_shift(self.groups,self.orders,a,False)
        self.assertEqual(first['advance'],pr.after(self.h))
        second=iv.second_shift(self.groups,a,b,first['advance'],False)
        raw=sc.scan(self.h,self.k)
        iv.assert_records({v['id']:v for v in second['pairs']},raw['pairs'],tuple(second['pairs'][0]))

    def test_bad_readout(self):
        k='13-MO'
        record=self.h[k]
        text=pages.page(record)
        for edit in [text.replace('18 37 45 69','18 37 45 68'),text.replace(' 27 |',' 26 |'),
                     text.replace('不接时只写五个编号','不接写 NN')]:
            with self.assertRaises(ValueError):
                self.decode(k,record,1,{},edit)

    def test_pass_and_letters(self):
        for k,case,g in [('13-MO',self.h['13-MO']['case'],1),('17-LX',self.k['17-LX']['case'],2)]:
            raw=tw.make(case,None)
            ans=self.decode(k,raw,g,{})
            self.assertEqual((ans['zone'],ans['edge'],ans['score']),(None,None,0))
        self.assertEqual(iv.old('ABCDEFGHJK','KJHGf'.upper()),'01234')
        self.assertEqual(iv.old('1234567890','09'),'89')
