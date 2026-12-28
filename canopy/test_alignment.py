from fractions import Fraction
from itertools import permutations
import unittest
from . import alignment as a,book


class Align(unittest.TestCase):
    def test_all_five_cell_orders(self):
        n=5
        ground=range(n)
        subsets=[{i for i in ground if mask>>i&1} for mask in range(1<<n)]
        for cap in range(n+1):
            columns=[]
            for p in subsets:
                columns.append([set(sorted(q,key=lambda i:i not in p)[:cap]) for q in permutations(ground)])
            for i,p in enumerate(subsets):
                for j,q in enumerate(subsets):
                    num=sum(x==y for x,y in zip(columns[i],columns[j],strict=True))
                    self.assertEqual(a.same_field(p,q,n,cap),Fraction(num,len(columns[i])))

    def test_twenty(self):
        self.assertEqual(a.same_field(range(18),range(20)),Fraction(1,190))
        self.assertEqual(a.same_field([1,2],[1,2]),1)
        self.assertEqual(a.same_field(range(0,20),range(1,21)),Fraction(1,70))
        self.assertEqual(a.same_field([28],range(20)),0)

    def test_commutation(self):
        h={}
        for k,c in book.CASES.items():
            e=f"(x+2*y)%5=={c['dx'] if c['arm']=='T' else 0}"
            h[k]=book.derive(k,dict(seq=len(h)+1,see=1,reject=0,end=e,**{'try':[]}))
        self.assertEqual(sum(r['prob'] for r in a.rows(h)),24)
        self.assertEqual(len(a.twins(h)),4)
        self.assertIn('24 对开格完全相同',a.report(h))
        with self.assertRaises(ValueError):
            a.compare(h['01-A'],h['01-T'],0,0)
