from fractions import Fraction
import unittest
from . import habit,world as w
from .test_dormant import replay_fixture


class TestOutOfTime(unittest.TestCase):
    def test_unknown(self):
        wire,first,classes=habit.predict([0]*7)
        self.assertEqual((wire,first,classes),(Fraction(1,2),Fraction(1,2),[Fraction(1,7)]*7))

    def test_no_leakage(self):
        h=replay_fixture(lambda g,b,t:w.start(b,t[1]) if g>6 else None)
        kept={k:v for k,v in h.items() if v['case']['gen']<7}
        book=habit.predictor(kept)
        self.assertEqual(book,habit.predictor(h))
        d=habit.compare(h,book)
        self.assertEqual(len(book['assignments']),280)
        self.assertEqual(d['all']['n'],280)
        self.assertEqual(set(d['all']['gen']),set(map(str,range(8,13))))
        self.assertTrue(all(x['n']==x['wired'] for x in d['F']['observed'].values()))
        book['tables']['price'].clear()
        with self.assertRaises(ValueError):
            habit.compare(h,book)

    def test_stable_label_predicts_a_style(self):
        h=replay_fixture(lambda g,b,t:w.start(b,t[1]) if w.model(b,g) in w.MODELS[:3] else None)
        d=habit.compare(h,habit.predictor(h))
        for a in ('F','P','all'):
            v=d[a]['mean']
            self.assertLess(v['model'][0],v['price'][0])
            self.assertLess(v['model'][0],v['base'][0])
        self.assertIn('280',habit.report(d))

    def test_rank_first_distinct_from_frequency(self):
        h=replay_fixture(lambda g,b,t:None)
        result=habit.compare(h,habit.predictor(h))
        self.assertEqual(sum(x['n'] for x in result['P']['observed'].values()),140)
        self.assertEqual(habit.loss([0]*7,0)[0],Fraction(1,4))
        self.assertEqual(habit.loss([0]*7,0)[2],Fraction(6,7))


if __name__=='__main__':
    unittest.main()
