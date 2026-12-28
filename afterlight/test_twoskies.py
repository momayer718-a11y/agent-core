"""Do not confuse a common visible surface with receipt of an identical effect."""
from copy import deepcopy
import unittest
from . import twoskies as t
from .relay import world as w
from .relay.test_relay import fixture


class Skies(unittest.TestCase):
    def test_visible_contrast(self):
        h=fixture('first')
        q=t.compare(h)
        self.assertEqual(q['clocks'],[57,59,71])
        self.assertEqual(q['groups'][1]['n'],6)
        self.assertEqual(q['groups'][3]['preserved'],3)
        r=t.one(h,57,'KD')
        self.assertTrue(r['same_words'])
        self.assertFalse(r['same_records'])
        for d in ('mid','final'):
            obs=r[d]
            self.assertEqual(obs['inputs'],[3,6])
            self.assertEqual(obs['detected'],2)
            self.assertEqual(obs['distinct_addresses'],490)
            one,two=obs['example']['scores']
            self.assertNotEqual(one,two)

    def test_no_probe_and_no_delivery(self):
        h=fixture('first')
        for g in (2,3):
            for k in 'KD':
                key=w.key(g,57,k)
                data=deepcopy(h[key]['info'])
                data['try']=[]
                h[key]=w.derive(h[key]['case'],data)
        row=t.one(h,57,'KD')
        self.assertTrue(row['same_records'])
        self.assertTrue(row['through'])
        self.assertTrue(row['preserved'])
        self.assertEqual(row['final']['detected'],0)
        h[w.key(3,57,'K')]['case']['incident']=6
        self.assertRaises(ValueError,t.one,h,57,'KD')

    def test_null_or_moved(self):
        q=t.compare(fixture('stop'))
        self.assertEqual(q['groups'][1]['n'],0)
        self.assertFalse(any(x['same_stops'] for x in q['rows']))
        self.assertEqual(t.classify([3,6],[6,3]),'交换')
        self.assertEqual(t.classify([3,6],[6,6]),'合流')
        self.assertEqual(t.classify([3,6],[4,5]),'两侧都改')
        self.assertEqual(t.classify([3,6],[1,6]),'一侧保留')

    def test_real_trials_need_both_sides(self):
        a=dict(trials=[dict(t=3,score=1,word='aaa',different=True),
                       dict(t=3,score=1,word='aab',different=True),
                       dict(t=4,score=2,word='i',different=True)])
        b=dict(trials=[dict(t=3,score=2,word='u',different=True)])
        pair,solo=t.intersection(a,b)
        self.assertEqual(pair['first']['words'],['aaa','aab'])
        self.assertTrue(pair['real_gap'])
        self.assertTrue(solo['any_gap'])
        self.assertFalse(solo['real_gap'])
        self.assertIsNone(solo['second'])
        b['trials'][0]['score']=1
        self.assertRaises(ValueError,t.intersection,a,b)
