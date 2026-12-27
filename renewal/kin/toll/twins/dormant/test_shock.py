import unittest
from . import probes,shock,test_probes


class TestTables(unittest.TestCase):
    def test_effect_and_history_are_distinct(self):
        d=probes.compute(test_probes.ideal())
        a,b=shock.comparison(d),shock.specificity(d)
        self.assertIn('| E−Z | 联合 | 56 | 56 | 0 | +56 |',a)
        self.assertIn('| W−E 实抹 | 联合 | 0 | 0 | 0 | +0 |',a)
        self.assertIn('| 对调方向 | 原样联合 | 56 | 28.0 |',b)
        self.assertEqual(b.count('](wake/'),84)

    def test_other_full_score_fails_original(self):
        h=test_probes.ideal()
        r=h['13-01-FXE']
        s=probes.w.row(1)['zones']['Y']
        h['13-01-FXE']=test_probes.make(r['case'],r['info']['seq'],probes.w.start(1,'Y'),s)
        d=probes.compute(h)
        self.assertEqual(d['profiles']['E']['all']['top'],56)
        self.assertEqual(d['profiles']['E']['all']['joint'],55)


if __name__=='__main__':
    unittest.main()
