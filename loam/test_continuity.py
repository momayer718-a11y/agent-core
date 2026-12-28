import unittest
from . import book,world,continuity


class Persistence(unittest.TestCase):
    def test_fruit_and_opening_are_required(self):
        h={}
        s=0
        for key,c in book.CASES.items():
            if c['seed']!=s:
                continue
            expr='x<5'
            if c['arm']=='S' and c['gen']==2:
                expr=None
            h[key]=book.derive(key,{'seq':len(h)+1,'see':1,'reject':0,'end':expr,'try':[]},h)
        r=continuity.follow(h,s,'R',True)
        self.assertEqual(len(r['last']),50)
        self.assertFalse(r['critical'])
        for arm in 'PDSR':
            self.assertFalse(continuity.follow(h,s,arm,False)['last'])
        self.assertFalse(continuity.follow(h,s,'D',True)['last'])
        self.assertFalse(continuity.follow(h,s,'S',True)['last'])
        p=continuity.follow(h,s,'P',True)
        common=set.intersection(*(set(world.field(0,g,'P',r['last'])) for g in range(1,5)))
        self.assertEqual(p['last'],common)
        self.assertEqual(common,p['critical'])
