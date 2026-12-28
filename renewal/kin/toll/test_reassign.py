"""Synthetic positive, constant, paired, empty and negative cases before shift three."""
from collections import Counter
from fractions import Fraction
import unittest

from . import reassign as r, world as w
from .test_children import examples,best
from .test_cost import fabricated


class Reassign(unittest.TestCase):
    def test_counts(self):
        a=[[int(i==j) for j in range(4)] for i in range(4)]
        b=r.evaluate(a)
        self.assertEqual(b['weights'],{0:9,1:8,2:6,4:1})
        self.assertEqual(b['mean'],'1')
        self.assertEqual(r.evaluate(a[1:]+a[:1])['excess'],'-1')
        c=r.evaluate([[v]*4 for v in (1,2,3,4)])
        self.assertEqual((c['fixed'],c['sensitive_answers'],c['actual']),(True,4,10))
        d=r.evaluate([[0,1,2,3]]*4)
        self.assertEqual((d['fixed'],d['sensitive_answers'],d['actual']),(True,0,6))
        self.assertEqual(r.combine([b,c,d])['weights'],{16:9*576,17:8*576,18:6*576,20:576})

    def test_paired(self):
        x,y=examples()
        z=fabricated(w.wave(3,w.handover(3,y)),best)
        d=r.gather(x,y,z)
        self.assertTrue(r.note(d))
        for k in r.METRICS:
            # Each P/U pair gives exactly the same response, so even moving
            # them cannot ever change their difference.
            self.assertEqual(d['total'][k]['P-U']['weights'],{0:24**18})
        for key in 'PU':
            self.assertEqual(d['total']['parent'][key]['actual'],72)
            self.assertEqual(d['total']['parent'][key]['mean'],'36')
        self.assertEqual(d['total']['parent']['U']['weights'],
                         r.combine([r.describe(Counter({0:4,2:16,4:4}),4,1) |
                                    {'sensitive_answers':4} for _ in w.SEEDS])['weights'])

    def test_order_and_empty(self):
        x,y=examples()
        wave=w.wave(3,w.handover(3,y))
        for answer in ('01234',None):
            z=fabricated(wave,lambda c:best(c) if c['task'][-1]=='P' else ([],answer))
            d=r.gather(x,y,z)
            self.assertTrue(r.files(x,y,z))
            for m in r.METRICS:
                a,b,delta=[d['total'][m][k] for k in r.KINDS]
                self.assertEqual((b['fixed_seeds'],b['excess']),(18,'0'))
                self.assertEqual(delta['excess'],a['excess'])
                self.assertEqual(delta['weights'],{t-b['actual']:n for t,n in a['weights'].items()})
                if answer is None:
                    self.assertEqual(b['actual'],0)
            if answer:
                # Check each figure directly from printed names, independent
                # of the canonical side and the contact kernel.
                total=0
                for c in wave:
                    if c['task'][-1]=='U':
                        total+=sum((i in answer)==(j in answer) for i,j in c['view']['contacts'])
                self.assertEqual(total,d['total']['contacts']['U']['actual'])
                self.assertGreater(d['total']['contacts']['U']['sensitive_answers'],0)
                self.assertTrue(Fraction(d['total']['contacts']['P']['excess'])>0)
