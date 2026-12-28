import unittest
from . import recurrence as r,world as w,probes
from .test_dormant import replay_fixture


class TestRecurrence(unittest.TestCase):
    def test_no_gap_or_no_competitor(self):
        for choice in (lambda g,b,t:None,lambda g,b,t:w.start(b,'X'),
                       lambda g,b,t:w.start(b,t[1]) if g%2 else None):
            d=r.compute(replay_fixture(choice))
            self.assertEqual(d['all']['n'],0)

    def test_return_after_one_or_more_blanks(self):
        def fill(g,b,t):
            if g==1:
                return w.start(b,probes.other(t[1]))
            if g in (2,3):
                return None
            return w.start(b,t[1] if t[0]=='P' else probes.other(t[1]))
        data=r.compute(replay_fixture(fill))
        self.assertEqual((data['all']['origin'],data['all']['visitor'],data['all']['blank']),(28,28,56))
        self.assertEqual(data['first_per_path']['blank'],56)
        self.assertEqual(data['categories']['F_opposite']['visitor'],28)
        self.assertTrue(all(x['blank_count']==2 for x in data['rows'] if x['case']!='blank'))

    def test_earlier_visitor_edge_can_have_same_effect(self):
        h=replay_fixture(lambda g,b,t:probes.peer(b,t[1]) if g%2 else None)
        d=r.compute(h,3)
        self.assertEqual((d['categories']['F_same']['visitor'],d['categories']['P_same']['visitor']),(28,28))
        self.assertEqual(d['categories']['F_opposite']['visitor'],0)
        self.assertEqual(r.report(d).count('](early/'),112)


if __name__=='__main__':
    unittest.main()
