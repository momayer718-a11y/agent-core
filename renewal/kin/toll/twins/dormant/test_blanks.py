import unittest
from . import blanks, probes, world as w
from .test_probes import ideal


class CheckTwelveBlanks(unittest.TestCase):
    def test_per_route_not_per_repeat(self):
        h=ideal()
        z=blanks.compute(h,probes.compute(h))
        v=z['summary']['empty']
        self.assertEqual((v['n'],v['bases']),(56,14))
        self.assertEqual(v['WE']['exact_joint']['both'],56)
        self.assertEqual(v['NZ']['exact_joint']['neither'],56)
        self.assertEqual(z['summary']['strict']['n'],0)
        self.assertEqual(blanks.report(z).count('](wake/'),224)

    def test_effective_trial_excludes_strict_only(self):
        h=ideal()
        for g in range(1,13):
            k=w.key(g,1,'PX')
            r=h[k]
            r['info']['end']=w.rename(1,g,'01234')+' NN'
            r['info']['try']=[]
            h[k]=w.derive(r['case'],r['info'])
        def test():
            q=next(x for x in blanks.selected(h) if x['id']=='01-PX')
            return q['empty'],q['strict']
        self.assertEqual(test(),(True,True))
        k=w.key(4,1,'PX')
        h[k]['info']['try']=['ABCDE '+w.rename(1,4,probes.peer(1,'X'))]
        h[k]=w.derive(h[k]['case'],h[k]['info'])
        self.assertEqual(test(),(True,False))

    def test_similar_answers_not_identical(self):
        a=dict(joint=True,zone='01379',out='39')
        b=dict(a,out='13')
        self.assertEqual(blanks.compare(a,b,'joint'),dict(neither=False,some=True,both=True,identical=False))


if __name__=='__main__':
    unittest.main()
