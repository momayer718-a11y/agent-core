"""The same probe cannot be counted twice when several natural branches share it."""
import unittest
from . import origin_test as labels
from .test_counterfactual import visitor


class Test(unittest.TestCase):
    def test_mixed_group(self):
        a=visitor(6,20,'K',1,'i')
        b=visitor(6,20,'D',1,'i')
        q=visitor(8,20,'B',1,'i')
        group=[(True,a),(True,b),(False,q)]
        v=labels.count(group)
        self.assertEqual([x['floor'] for x in v['layers']],[1,1,1,1])
        self.assertEqual(v['layers'][-1]['mixed_rows'],3)
        self.assertEqual(v['layers'][-1]['ceiling'],2)
        self.assertRaises(ValueError,labels.count,group+[(False,q)])

    def test_alternate_word(self):
        r=visitor(6,20,'K',1,'i')
        a=(True,r)
        for word,seen,floor in [('v',1,[1,0,0,0]),('ai',1,[1,1,0,0]),('i',2,[1,1,1,0])]:
            q=visitor(8,20,'B',1,word)
            q['info']['see']=seen
            v=labels.count([a,(False,q)])
            self.assertEqual([x['floor'] for x in v['layers']],floor)
