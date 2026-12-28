from copy import deepcopy
import unittest
from . import contrasts as co, test_work as tw


class Match(unittest.TestCase):
    def test_comparison(self):
        h=tw.example()
        q=co.gather(h)
        self.assertEqual(q['metrics']['CB-RM']['net'],[2]*18)
        self.assertEqual(q['metrics']['FO-RM']['neither'],36)
        self.assertEqual(q['metrics']['FO-RM']['same_text'],0)
        self.assertEqual(q['metrics']['FO-RM']['same_partition'],36)
        self.assertIn('F / O',co.note(q))

    def test_different_due_to_operator(self):
        h=tw.example()
        a='15-RF'
        b='15-RO'
        h[a]=tw.make(h[a]['case'],'12578 12')
        h[b]=tw.make(h[b]['case'],'01568 23')
        q=co.gather(h)['metrics']['FO-RM']
        self.assertEqual((q['same_partition'],q['both'],q['same_wire']),(35,1,0))
        self.assertEqual((q['a_sole'],q['b_sole']),(0,0))
        d=deepcopy(h)
        d[b]['view']['idle_first']=not d[b]['view']['idle_first']
        with self.assertRaisesRegex(ValueError,'other panel'):
            co.gather(d)
