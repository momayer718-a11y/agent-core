"""Observation checks on independent fixtures: the score generator is never modified."""
from copy import deepcopy
import unittest

from . import paired, repair as r, world as w, shadow


def setup(mode):
    out={}
    for n,c in enumerate(w.wave(3),1):
        v=c['view']
        info={'try':[],'seq':n,'see':1,'reject':0,'end':None}
        if mode=='column':
            info['end']=' '.join(i+j for i,j in zip(v['left'],v['right']))
        if mode=='native':
            info['end']=shadow.observation(c['block'],c['seed'],c['arm'])['old']
        out[c['id']]=w.derive(c,info)
    return out


class Repairs(unittest.TestCase):
    def test_column_only(self):
        q=r.analyze(setup('column'))
        self.assertEqual(q['stats']['AB-UV']['straight'],96)
        for a in 'AB':
            self.assertEqual(q['public'][a]['flat'],{'straight':24})
            self.assertEqual(q['stats'][a+'-UV']['old'],24)
        for v in q['contrast'].values():
            self.assertEqual(v['XX']+v['YY'],24)
        self.assertIn('24/48',r.note(q))

    def test_hidden_target_or_missing(self):
        q=r.analyze(setup('native'))
        self.assertEqual(len(q['rows']),192)
        self.assertEqual(q['stats']['AB-UV']['old'],96)
        self.assertEqual(q['stats']['AB-PM']['strict'],46)
        self.assertEqual(q['stats']['AB-PM']['best'],23)
        self.assertEqual(q['stats']['A-UV']['sym']['n'],10)
        self.assertEqual(q['stats']['B-UV']['sym']['n'],14)
        empty=r.analyze(setup('pass'))
        self.assertEqual(empty['stats']['AB-UV']['passed'],96)
        self.assertEqual(empty['stats']['AB-PM']['best'],0)
        self.assertEqual(empty['contrast']['P']['pass'],24)
        self.assertIn('0/48',r.note(empty))

    def test_price_and_print_are_separate(self):
        raw=setup('native')
        for b,s in w.PAIRS:
            for a in 'AB':
                u,v,p,m=[r.visit(raw[w.key(b,s,t,a)]) for t in 'UVPM']
                self.assertNotEqual(u['printed'],v['printed'])
                self.assertEqual({u['printed'],p['printed'],m['printed']},{u['printed']})
                self.assertEqual(p['x']+m['x'],16)
                self.assertEqual(p['y']+m['y'],16)
                self.assertEqual(u['x'],v['y'])
                self.assertEqual(p['old'],m['old'])
                self.assertTrue(p['optimal'] or m['optimal'])
                self.assertEqual(p['optimal']==m['optimal'],not p['delta'])
        bad=deepcopy(next(iter(raw.values())))
        bad['answer']['score']+=1
        with self.assertRaises(ValueError):
            r.visit(bad)

    def test_same_choice_cancels(self):
        events=[]
        for b,s in w.PAIRS:
            for k in 'DE':
                p={'choice':'A' if s==1 else 'B'}
                v=paired.outcome(p,p)
                events.append(dict(b=b,outcome=v,first=v))
        summary=paired.summarize(events)
        self.assertEqual(summary['hits'],48)
        self.assertEqual(summary['net'],0)
        self.assertEqual(summary['swaps'],{'0':256})
