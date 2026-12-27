import unittest
from itertools import product
from collections import Counter
from . import sensitivity as sn, test_successors as ts


class Archives(unittest.TestCase):
    def test_unweighted_four(self):
        prior=sn.archive(13)
        self.assertEqual(len(prior),4)
        self.assertEqual(sum(r['early'] for r in prior),2)
        self.assertEqual([(r['zone'],r['edge']) for r in prior if r['authentic']],[('02457','45')])

    def test_aggregate(self):
        a,k=ts.simulated(True)
        d=sn.gather(a,k)
        q=d['FBO']['metrics']['real_partition']
        self.assertEqual((q['all']['minimum'],q['all']['maximum']),(0,54))
        self.assertEqual((q['balanced']['minimum'],q['balanced']['maximum']),(27,27))
        self.assertEqual(q['balanced']['total'],12745441280)
        self.assertEqual(q['all']['total'],68719476736)
        self.assertIn('链',sn.note(d,True))
        self.assertIn('接回',sn.note(d,False))

    def test_exhaust_small(self):
        a,k=ts.simulated()
        d=sn.gather(a,k)
        rows=d['FBO']['choices']
        sub=[rows[i-1] for i in [1,5,9,13,15,17]]
        for metric in d['FBO']['metrics']:
            counts=Counter(sum(item[metric] for item in entries)
                           for entries in product(*sub) if sum(e['early'] for e in entries)==3)
            q=sn.count(sub,metric,3)
            self.assertEqual(dict(q['frequencies']),dict(counts))
            for key,example in [('minimum','low_example'),('maximum','high_example')]:
                records=[next(a for a in row if a['edge']==e) for row,e in zip(sub,q[example],strict=True)]
                self.assertEqual(sum(r['early'] for r in records),3)
                self.assertEqual(sum(r[metric] for r in records),q[key])
