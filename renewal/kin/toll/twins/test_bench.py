import unittest
from copy import deepcopy
from . import bench
from .test_work import example,make


class Baseline(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.h=example()
        cls.d=bench.gather(cls.h)

    def test_inertia(self):
        q=self.d['main']['B']
        self.assertEqual([q[k] for k in ('added','first','first_restore','own_restore')],[36,36,6,12])
        self.assertEqual(self.d['all']['lex'],336)
        self.assertEqual(self.d['halves']['FCBOYRM']['chosen_y'],72)
        self.assertEqual(self.d['halves']['FCBOXRM']['chosen_y'],0)
        self.assertIn('126',bench.note(self.d))

    def test_none_vs_no_points(self):
        h=self.h.copy()
        h['17-MZ']=make(h['17-MZ']['case'],'01234 14',['01234 14'])
        q=bench.inspect(h,'17-MZ')
        self.assertTrue(q['restored'] and q['lex'] and q['fixed'] and q['top'])
        self.assertEqual((q['result'],q['n_best']),('other',126))
        h['17-RZ']=make(h['17-RZ']['case'],None)
        q=bench.inspect(h,'17-RZ')
        self.assertFalse(q['fixed'] or q['lex'] or q['added'] or q['outside'])

    def test_swaps_require_same_problem(self):
        h=deepcopy(self.h)
        h['13-RO']['case']['view']['points']=0
        with self.assertRaisesRegex(ValueError,'role'):
            bench.inspect(h,'13-MO')
        h['13-RF']['answer']['score']=2
        with self.assertRaises(ValueError):
            bench.inspect(h,'13-RF')
