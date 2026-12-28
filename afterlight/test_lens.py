"""The offline reader must preserve real transitions separately from recomputations."""
import json
from unittest import TestCase
from . import lens,world,reference
from .test_afterlight import fixture as sample
from .prism.test_prism import sample as triplet
from .relay.test_relay import fixture as relay


class Offline(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cases=sample(1)|sample(2)|triplet("first")|relay("first")
        cls.page=lens.html(cls.cases)
        marker='<script id="data" type="application/json">'
        cls.payload=json.loads(cls.page.split(marker)[1].split('</script>')[0])

    def test_actual_transmission_and_all_peaks(self):
        rec=self.payload['records']
        self.assertEqual(len(rec),792)
        self.assertEqual(sum(len(q['received']) for q in rec.values()),432)
        for key,q in rec.items():
            src=self.cases[key]
            self.assertEqual(q['t'],src['answer']['parts'][0])
            self.assertEqual(q['score'],src['answer']['score'])
            self.assertEqual(q['previews'],[[v['expr'],v['parts'][0],v['score']] for v in src['tests']])
            if q['d']!=1:
                self.assertEqual(q['peaks'][0],reference.choices(src['view'])['first'])
                self.assertEqual(set(q['peaks']),{i for i,n in enumerate(src['view']['dust'])
                                 if n==max(src['view']['dust'])})
            for branch,e in q['received'].items():
                child=rec[world.key(src['case']['gen']+1,q['b'],branch)]
                self.assertEqual(child['e'],e)
            if 37<=q['b']<=54 or q['phase']>2:
                self.assertFalse(q['received'])

    def test_empty_word_never_becomes_instant_zero(self):
        for row in lens.data(triplet("pass")|relay("stop"))['records'].values():
            self.assertIsNone(row['t'])
            self.assertEqual(row['score'],0)
            self.assertFalse(row['word'])
            self.assertFalse(any(row['received'].values()))

    def test_witness_questions_never_select_a_hidden_history(self):
        rows=self.payload['names']
        self.assertEqual(len(rows),4)
        self.assertEqual(len(self.payload['questions']),24)
        for q in self.payload['questions']:
            for g in q['groups']:
                left=[(i+1,b) for i,b in enumerate(rows) if
                      (q['v'] in b['old'][q['e']-1])==g['answer']]
                self.assertEqual(g['ids'],[i for i,_ in left])
                for name,values in g['positions'].items():
                    self.assertEqual(values,sorted({item['homes'][name] for _,item in left}))
        self.assertNotIn('@@PUBLIC@@',self.page)
        self.assertIn("default-src 'none'",self.page)
