import unittest
from . import opportunities as o, probes, world as w
from .test_probes import ideal


class CheckAlternativeScores(unittest.TestCase):
    def test_incompatible(self):
        p=o.potential(2,'39')
        self.assertEqual((p['keep']['n'],p['keep']['copies'],p['empty']['n'],p['once']['n']),(12,2,6,10))
        self.assertEqual(p['keep']['zones'],p['once']['zones'])
        self.assertEqual((p['gained'],p['lost']),(6,0))
        a=o.evaluate(dict(id='example',mode='W',incoming='39',zone='01248',out='39',seed=2,score=28),p)
        self.assertTrue(a['sensitive'] and a['promoted'] and a['zone_survives'])
        self.assertEqual(a['empty'],a['once'])
        self.assertEqual(o.grid(2,'39')[('01248','37')],(28,28))

    def test_replacement_is_not_copying(self):
        p=o.potential(5,'24')
        a=o.evaluate(dict(id='example',mode='W',incoming='24',zone='01359',out='28',seed=5,score=29),p)
        self.assertTrue(all(a['optimum'].values()))
        self.assertFalse(a['promoted'] or a['sensitive'] or a['copy'])
        self.assertEqual((p['gained'],p['lost']),(0,3))

    def test_all_84_nonempty_entries(self):
        for b in w.SEEDS:
            for edge in w.row(b)['code']:
                p=o.potential(b,edge)
                self.assertEqual(p['once']['best'],p['keep']['best'])
                self.assertEqual(p['once']['zones'],p['keep']['zones'])
                self.assertEqual(p['once']['copies'],0)
                self.assertEqual(p['keep']['n']-p['once']['n'],p['keep']['copies'])
                self.assertTrue(p['keep']['copies']>0)

    def test_already_empty_not_treated(self):
        h=ideal()
        d=o.analyze(h,probes.compute(h))
        self.assertEqual(d['rows'],[])
        self.assertIn('882',o.report(d))


if __name__=='__main__':
    unittest.main()
