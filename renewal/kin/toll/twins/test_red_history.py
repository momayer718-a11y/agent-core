"""Check the old machine in its public numeric labels, without old outcome/evaluate."""
from copy import deepcopy
from itertools import combinations
import unittest
from . import red_history as rh, test_successors as ts


class RedEvidence(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.h,cls.k=ts.simulated()
        cls.d=rh.gather(cls.k)

    def test_all_draws_and_scores(self):
        records=rh.archive.replay(1)
        for c in self.d['catalogs'].values():
            b=c['seed']
            r=records[c['source']]
            v=r['view']
            labels=rh.past.layout(b)['names']
            mapping=dict(zip(labels[3],labels[1],strict=True))
            fee=v['options'][c['options'][0]][1] if c['options'] else 0
            universe=c['cases']
            self.assertEqual(len(universe),126)
            for z,outcome in universe.items():
                ids={mapping[t] for t in z}
                if c['local']:
                    queue=c['rotor']
                    marks=[]
                    for side in (set(z),set(queue)-set(z)):
                        part=[t for t in queue if t in side]
                        marks+=[''.join(sorted(part[j:j+2])) for j in (0,2)]
                    self.assertEqual(sorted(marks),outcome['marks'])
                else:
                    self.assertEqual(c['red'],outcome['marks'])
                score=100-fee
                for side in (ids,set(v['letters'])-ids):
                    score-=sum(v['matrix'][v['letters'].index(x)][v['letters'].index(y)]
                               for x,y in combinations(sorted(side),2))
                    if set(v['mark'])<=side:
                        score+=v['premium']
                self.assertEqual(score,outcome['score'])
            self.assertEqual(sum(r['original'] for r in universe.values()),1)
            self.assertEqual(sum(r['preserves'] for r in universe.values()),6)

    def test_explains_without_producing(self):
        c=self.d['catalogs']['11']
        self.assertEqual(c['first'],'02569')
        self.assertEqual(c['second'],'04678')
        self.assertEqual(c['cases']['02567'],dict(marks=['06','13','27','48'],score=86,
                         preserves=True,printed=False,original=False,paid_match=False))
        self.assertTrue(c['cases']['04678']['printed'])
        self.assertFalse(c['cases']['04678']['paid_match'])
        other=self.d['catalogs']['2']['cases']['03478']
        self.assertTrue(other['paid_match'])
        self.assertFalse(other['original'])

    def test_coverage(self):
        tables=self.d['counts']
        self.assertEqual((tables['local']['all']['n'],tables['bypass']['all']['n']),(182,70))
        self.assertEqual(tables['bypass']['all']['printed'],70)
        self.assertIn('11-PA',rh.note(self.d))
        with self.assertRaisesRegex(ValueError,'incomplete'):
            rh.gather({})

    def test_wrong_red(self):
        k=deepcopy(self.k)
        k['11-MBV']['view']=deepcopy(k['11-MBV']['view'])
        k['11-MBV']['view']['red'].pop()
        with self.assertRaisesRegex(ValueError,'wrong red panel'):
            rh.gather(k)
