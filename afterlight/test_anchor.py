"""Which external facts would break the name symmetry?"""
from unittest import TestCase
from itertools import combinations
from . import anchor


class WitnessTest(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data=anchor.questions()
        cls.rows=cls.data['questions']

    def test_every_answer_keeps_one_copy_of_each_translation(self):
        self.assertEqual({(e,v) for e in range(1,7) for v in '3479'},
                         {(r['e'],r['v']) for r in self.rows})
        self.assertEqual(len(self.rows),24)
        for r in self.rows:
            left,right=r['groups']
            self.assertFalse(left['answer'])
            self.assertTrue(right['answer'])
            self.assertEqual(sorted(left['ids']+right['ids']),[1,2,3,4])
            self.assertEqual(left['ids'],[i for i,s in enumerate(r['trace'],1) if s=='0'])

    def test_equal_size_answers_resolve_different_histories(self):
        a,b=self.rows[8:10]
        self.assertEqual((a['trace'],b['trace']),('1100','1010'))
        self.assertEqual(a['fixed'],['01289'])
        self.assertEqual(b['fixed'],['01248'])
        for g in a['groups']:
            self.assertEqual(g['positions']['01248'],[122,123])
        self.assertEqual([g['positions']['01248'] for g in b['groups']],[[123],[122]])
        self.assertEqual(self.data['counts'],{'01248':8,'01289':8,'neither':8})

    def test_all_and_only_cross_orientation_pairs_work(self):
        names=[r['fixed'] for r in self.rows]
        expected=[[i+1,j+1] for i,j in combinations(range(24),2)
                  if names[i] and names[j] and names[i]!=names[j]]
        self.assertEqual(len(expected),64)
        self.assertEqual(self.data['distinguishing_pairs'],expected)
        self.assertEqual(self.data['pair_trials'],276)
