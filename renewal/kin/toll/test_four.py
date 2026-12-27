"""Fixed answers for the supplementary checks. No real visitor is replaced."""
import unittest
from . import four, pages, readout as ro, world as w
from .test_cost import fabricated,action


class Four(unittest.TestCase):
    def test_subjects(self):
        history=pages.replay(1)
        def ideal(c):
            values=ro.parse(c['seed'],2,c['view'])[1]
            t=c['task']
            if t[0]=='O' or t in ('ZA','ZB'):
                aim=w.target(c['seed'],t[1])
                if aim in values.values():
                    return [],action(c,aim)
            return [],action(c,values['12'])
        def avoid(c):
            if c['task'].startswith('Z'):
                return [],None
            return ideal(c)
        offers=w.wave(2,w.handover(2,history))
        y=fabricated(offers,ideal)
        d=four.gather(history,y)
        self.assertEqual(d['totals']['observed'],7)
        self.assertEqual(d['totals']['strict'],7)
        self.assertEqual(d['totals']['strict_confirmed'],0)
        self.assertTrue(four.note(d))
        y=fabricated(offers,avoid)
        d=four.gather(history,y)
        self.assertEqual(d['totals']['observed'],0)
        self.assertEqual(d['totals']['paired'],0)
        self.assertEqual(d['totals']['strict'],0)
        self.assertTrue(four.note(d))
        self.assertEqual(len(d['uses']),26)
        self.assertEqual(d['uses']['10-ZH'],2)
