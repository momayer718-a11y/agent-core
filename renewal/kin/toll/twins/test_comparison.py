"""Counterfactual swaps of observer labels leave all task states alone."""
import unittest
from . import comparison as c, world as w, readout as rd
from .test_work import example, make


class Exchange(unittest.TestCase):
    def test_history_free(self):
        h=example()
        d=c.gather(h)
        row=d['groups']['IFBC']
        self.assertEqual((row['n'],row['own'],row['cross'],row['same'],row['early']),(20,8,8,20,40))
        self.assertEqual(d['exchange']['histogram'],[[0,32]])
        self.assertEqual([t['last'] for t in d['witness']],[True]*8)
        self.assertIn('05689',c.note(d))

    def test_exact_and_exchanged(self):
        h=example()
        for side,field in [('R','old'),('M','different')]:
            for level in w.EXTRA:
                k=w.key(19,side+level)
                solution=rd.render(19,1,w.row(19)[field])
                h[k]=make(h[k]['case'],solution+' NN')
        q=c.gather(h)
        self.assertEqual(q['groups']['IFBC']['both_own'],4)
        self.assertEqual(q['exchange']['histogram'],[[-8,16],[8,16]])
        self.assertEqual(q['exchange']['actual'],8)
        for level in w.EXTRA:
            a,b=[w.key(19,s+level) for s in 'RM']
            h[a],h[b]=make(h[a]['case'],h[b]['info']['end']),make(h[b]['case'],h[a]['info']['end'])
        swap=c.gather(h)
        self.assertEqual(swap['exchange']['actual'],-8)
        self.assertEqual(swap['groups']['IFBC']['both_cross'],4)
        self.assertEqual(swap['groups']['IFBC']['same_state'],q['groups']['IFBC']['same_state'])
