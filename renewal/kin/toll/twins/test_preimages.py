from copy import deepcopy
import unittest

from . import preimages as pi, test_successors as ex


class Preimages(unittest.TestCase):
    def test_individual_consistency_vs_matching_their_number(self):
        p=pi.compare(('L','R','R'),('L','R','R'))
        self.assertEqual((p['observed'],p['low'],p['high'],p['fixed_guess']),(3,1,3,2))
        self.assertEqual(p['counts'],{'1':4,'3':2})
        self.assertEqual(p['mean'],'5/3')
        q=pi.compare(('L','R','R'),('L','L','L'))
        self.assertEqual((q['observed'],q['low'],q['high'],q['fixed_guess']),(1,1,1,2))
        self.assertEqual(q['mean'],'1')

    def test_passes_and_missing(self):
        q=pi.compare((None,None,None),(None,None,None))
        self.assertEqual(q['counts'],{'0':6})
        self.assertEqual(q['fixed_guess'],0)
        self.assertEqual(pi.compare(('A','B'),('C',None))['high'],0)
        for x,y in (((),()),(('a',),('b','c')),(('A',)*7,('B',)*7)):
            with self.assertRaises(ValueError):
                pi.compare(x,y)

    def test_v_only_and_screen_integrity(self):
        h,k=ex.simulated()
        k={name:r for name,r in k.items() if name.endswith('V')}
        d=pi.gather(h,k)
        g=d['groups']
        self.assertEqual(g['all']['n'],108)
        self.assertEqual(g['all']['n'],g['mixed']['n']+g['constant']['n'])
        self.assertLessEqual(g['opposite']['screens'],g['mixed']['screens'])
        self.assertIn('108',pi.note(d))
        bad=deepcopy(k)
        bad['13-MOV']['view']['blue'].clear()
        with self.assertRaisesRegex(ValueError,'wrong handover|score drift|score'):
            pi.gather(h,bad)
