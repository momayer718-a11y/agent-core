"""Checks on public data only. No test creates a participant."""
from copy import deepcopy
import json
import unittest
from . import results, pages, world as w, lines, verify
from loam import check


class FinalTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.h = pages.replay()
        cls.record, cls.counts = results.verify_all()

    def test_no_replacement_and_observed_margins(self):
        d = self.record
        self.assertEqual((d['unique_visits'], d['route_slots']), (32, 48))
        self.assertEqual([p['raw_margins'] for p in d['blocks']], [[-7,0,-7],[8,8,4]])
        self.assertFalse(any(p['raw_pass'] or p['passes_direction'] for p in d['blocks']))
        self.assertEqual([(p['block'],p['path']) for p in d['chains'] if p['extra_tool']], [(2,'3V')])
        self.assertFalse(any(p['gap_fruit']==0 for p in d['pairs']))

    def test_exact_returns_and_controls(self):
        d = {(r['block'],r['path']):r for r in self.record['chains']}
        self.assertEqual({k for k,v in d.items() if not v['diff_24']}, {(1,'3L'),(1,'4L'),(1,'3U')})
        for row in d.values():
            if not row['diff_24']:
                self.assertEqual((row['diff_23'],row['diff_34']),(100,100))
        self.assertEqual([d[1,t]['diff_24'] for t in ('3V','4V')],[37,18])
        self.assertEqual([d[1,t]['hits_if_keep_second'] for t in ('3V','4V')],[12,13])
        self.assertEqual([d[1,t]['observed_hits'] for t in ('3V','4V')],[17,18])

    def test_shorter_form_and_first_attempt(self):
        h = self.h
        u,v = (h['01-'+g+'-3L']['info']['end'] for g in '24')
        self.assertEqual([len(u),len(v)],[27,13])
        self.assertTrue(check.compare(u,v)['same'])
        self.assertFalse(check.compare(u,v)['extended'])
        q = [h['02-1-'+t+'L'] for t in '34']
        self.assertEqual(q[0]['tests'][0]['picks'],q[1]['tests'][0]['picks'])
        self.assertEqual([t['tests'][0]['score'] for t in q],[106,117])
        for lane in 'LUV':
            a,b = (w.handoff(2,2,lane,dict(t,answer=t['tests'][0])) for t in q)
            self.assertEqual(a,b)

    def test_row_readout_and_weather(self):
        m = lines.classify(self.h)
        self.assertEqual(len(m),6)
        self.assertTrue(all(q['fee']==0 and q['exact'] for q in m))
        self.assertEqual(self.counts[:3], [('y',252,252,204,204),('x',252,252,252,252),
                                         ('both',504,504,456,456)])
        self.assertIsNone(lines.lines({10*i+j for i in range(5) for j in range(5)}))
        merges = json.loads((w.HERE/'merges.json').read_text())
        self.assertEqual([q['moves'] for q in merges],[None,None,10,4,8,None])

    def test_missing_tool_violation_or_wrong_shape_cannot_pass(self):
        receipts = json.loads((w.HERE/'receipts.json').read_text())
        receipts['scope_exceptions'] = []
        with self.assertRaises(ValueError):
            results.check_receipts(self.h,receipts)
        d = deepcopy(self.h)
        d['02-4-3V']['s'] += 1
        with self.assertRaises(ValueError):
            verify.audit(d)
