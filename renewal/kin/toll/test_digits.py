"""Check overlapping templates, unordered complements, and the prior display."""
import unittest
from . import digits, theory, world as w
from .test_children import examples
from .test_cost import fabricated


class Order(unittest.TestCase):
    def test_shapes(self):
        self.assertEqual(digits.norm('56789'),'01234')
        self.assertEqual(digits.norm('05218'),'01258')
        for m in theory.all_matchings():
            contacts=w.print_edges(m,w.ABC[3])
            values=digits.choices(contacts)
            def keep(q):
                z=digits.norm(values[q])
                return sum((i in z)==(j in z) for i,j in contacts)
            self.assertEqual((keep('two'),keep('copy')),(4,3))

    def test_pairing(self):
        x,y=examples()
        wave=w.wave(3,w.handover(3,y))
        def choose(v):
            return [],digits.choices(v['view']['contacts'])['line' if v['task'][-1]=='U' else 'two']
        z=fabricated(wave,choose)
        v=digits.gather(x,y,z)
        self.assertEqual(len(v['paired']['全部']['predicted']),72)
        self.assertEqual(v['paired']['全部']['same'],v['conflicts']['equal'])
        self.assertEqual(v['totals']['two']['held'],288)
        self.assertEqual(v['totals']['copy']['held'],216)
        self.assertEqual(len(v['paired']['两法分开']['same']),0)
        z=fabricated(wave,lambda v:([],None))
        summary=digits.gather(x,y,z)['paired']['全部']
        self.assertEqual(summary['metrics']['P']['skip'],72)
        self.assertFalse(summary['same']+summary['predicted'])
        self.assertTrue(digits.files(x,y,z))
