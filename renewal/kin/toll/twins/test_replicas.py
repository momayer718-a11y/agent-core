from copy import deepcopy
import unittest
from . import replicas as r, test_successors as ts, test_work as ex


class Repeated(unittest.TestCase):
    def test_pool_unchanged(self):
        a,k=ts.simulated(True)
        d=r.gather(a,k)
        self.assertEqual(d['groups']['all']['group_count'],63)
        self.assertEqual(d['groups']['bare']['visits'],108)
        self.assertEqual(d['groups']['bare']['group_count'],18)
        self.assertEqual(d['sub']['same']['n'],54)
        self.assertEqual(d['sub']['opposite_self']['n'],0)
        self.assertIn('54',r.note(d))

    def test_two_equal_maxima(self):
        a,k=ts.simulated()
        key='13-RFN'
        k[key]=ex.make(k[key]['case'],'ABDGH')
        d=r.gather(a,k)
        self.assertEqual(d['groups']['bare']['disagree_top'],1)
        self.assertEqual(d['sub']['all']['same_n'],53)
        self.assertEqual(d['sub']['all']['ntop'],54)
        k[key]=ex.make(k[key]['case'],None)
        d=r.gather(a,k)
        self.assertEqual(d['groups']['bare']['disagree_top'],0)
        self.assertEqual(d['sub']['all']['ntop'],53)

    def test_disturbed_graph(self):
        a,k=ts.simulated()
        v=deepcopy(k)
        v['13-MOV']['view']['blue']=v['13-RFN']['view']['blue']
        with self.assertRaises(ValueError):
            r.gather(a,v)
