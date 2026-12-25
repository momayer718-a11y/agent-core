import unittest
from . import alternatives as alt,check


class Matched(unittest.TestCase):
    def test_same_score_is_insufficient(self):
        v=dict(fruit=[0,2,20],cost=1)
        r=dict(view=v,answer=check.independent('x==0',v))
        opts=['x==0','y==0','x<5','bad','1//0','1','x==0 and y!=4 or x==1 and y==4',
              'x==0 and y!=4 or x==1 and y==4','x==0 and y!=4 or (x==1 and y==4)']
        out=alt.alternatives(r,opts)
        self.assertEqual(len(out),1)
        other=next(iter(out))
        self.assertEqual(other^set(r['answer']['picks']),{40,41})
        self.assertEqual(check.independent('y==0',v)['score'],r['answer']['score'])
        self.assertNotIn('y==0',out.values())

    def test_variants(self):
        source='x==2 and y==0'
        v=list(alt.variants(source))
        self.assertEqual(len(v),20)
        self.assertTrue(all(sum(u!=w for u,w in zip(t,source,strict=True))==1 for t in v))
        self.assertFalse(list(alt.variants(None)))
