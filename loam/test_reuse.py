from unittest import TestCase
from . import reuse,book,world


class Reuse(TestCase):
    def test_cardinality_on_all_weather(self):
        for s in range(32):
            for g in range(1,5):
                order=world.rain(s,(g%4)+1)
                for n in range(51):
                    marked=set(order[:n])
                    self.assertEqual(len(marked&set(world.field(s,g,'P',marked))),min(n,18))
                    self.assertFalse(marked&set(world.field(s,g,'D',marked)))

    def test_counterfactual_on_full_and_partial_views(self):
        h={}
        for k,c in book.CASES.items():
            if c['seed']<8 and c['arm'] in 'PDSRF':
                e='x<5' if c['gen']<2 else 'y>=6 and x<5'
                h[k]=book.derive(k,{'seq':len(h)+1,'end':e,'try':[],'see':1,'reject':0},h)
        z=reuse.compare(h,1,2,'P')
        self.assertTrue(z['repeat'])
        self.assertEqual([z[k] for k in ('score','previous_score','encounter','alternative_n','neutral_n')],
                         [112,148,18,9,3])
        self.assertIn('02-P2',reuse.summary(h,'group-2'))
