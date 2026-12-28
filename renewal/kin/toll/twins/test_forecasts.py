import unittest
from . import forecasts as f, test_successors as s, test_work as tw


class Advance(unittest.TestCase):
    def test_schedule(self):
        a,k=s.simulated()
        records,forecasts=f.ledger(a)
        self.assertEqual((len(records),len(forecasts)),(108,252))
        self.assertEqual(forecasts['13-MOV']['target'],'Y')
        self.assertEqual(forecasts['13-MON']['target'],'X')
        self.assertIn('ABCDK',f.book(a))
        claimed=[x for values in f.NOTES.values() for x in values]
        self.assertEqual(len(set(claimed)),len(claimed))
        self.assertEqual(len(claimed),27)
        self.assertIn('| 全体 | 252 | 252 | 0 | 0 |',f.score(a,k))
        key='13-RFN'
        k[key]=tw.make(k[key]['case'],'ABDGH')
        other='13-RBN'
        k[other]=tw.make(k[other]['case'],None)
        self.assertIn('| 全体 | 252 | 250 | 1 | 1 |',f.score(a,k))
