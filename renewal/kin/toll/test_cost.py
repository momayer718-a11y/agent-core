"""Hypothetical actions are built in memory. No entry or study pages are used."""
from itertools import combinations
import unittest
from . import first as f, world as w, theory as th


def action(c,z,mode=''):
    return None if z is None else (w.displayed(c['seed'],c['gen'],z)+' '+mode).strip()


def fabricated(cases,policy):
    records={}
    for seq,c in enumerate(cases,1):
        trial,end=policy(c)
        records[c['id']]=w.derive(c,dict(seq=seq,see=1,**{'try':trial},end=end,reject=0))
    return records


def offer(c):
    x=c['task']
    b=c['seed']
    l=w.layout(b)
    target=w.target(b,x[1])
    mark=l['mode']
    other='X' if mark=='Y' else 'Y'
    if x[0] in 'OK':
        return [action(c,l['ref'])],action(c,target)
    if x[0]=='C':
        return [action(c,target,other)],action(c,target,mark)
    if x[0]=='R':
        return [],action(c,l['ref'],other)
    if x[0]=='F':
        return [],action(c,target,'X')
    return [],action(c,target)


class Counterexamples(unittest.TestCase):
    def test_prices(self):
        h=fabricated(w.wave(1),offer)
        data=f.run(h)
        text=f.note(data)
        self.assertIn('36/36',text)
        d=data['counts']
        for x in 'KO':
            self.assertEqual((d[x]['strong_sort'],d[x]['restores_group'],d[x]['shortfall']),(36,36,72))
        self.assertEqual((d['C']['strong_fee'],d['C']['restores_press'],d['C']['shortfall']),(36,36,36))
        self.assertEqual((d['R']['fee'],d['R']['sorting'],d['R']['shortfall']),(36,72,108))
        self.assertEqual(f.letters(data,'F'),[20,16,18,0,0])
        self.assertEqual(f.letters(data,'C'),[10,8,0,18,0])
        self.assertEqual(f.arms(data,'K'),[18,0,0,0,0,0,18,18])
        self.assertEqual(d['F']['compatible'],18)
        self.assertEqual(d['P']['same'],36)

    def test_untaken(self):
        h=fabricated(w.wave(1),lambda c:([],None))
        d=f.run(h)
        f.note(d)
        self.assertTrue(all(x['missing'] and not x['fee'] and not x['local'] for x in d['rows']))
        self.assertTrue(all(x['shortfall']==x['top'] and not x['compatible'] for x in d['rows']))
        self.assertEqual(f.letters(d,'F'),[0,0,0,0,18])
        self.assertEqual(f.arms(d,'K'),[0,0,0,0,0,18,0,0])

    def test_ordinary_errors(self):
        h=fabricated(w.wave(1),lambda c:([],action(c,w.layout(c['seed'])['ref'],c['view']['order'][:1])))
        d=f.run(h)
        f.note(d)
        self.assertEqual(d['counts']['C']['paid_press'],18)
        self.assertEqual(d['counts']['C']['restores_press'],0)
        self.assertEqual(d['counts']['P']['lower_H'],36)
        self.assertEqual(d['counts']['O']['strong_sort'],0)
        self.assertEqual(d['counts']['K']['paid_group'],0)
        self.assertFalse(any(x['checked'] or x['above_all'] for x in d['rows']))

    def test_six_ways(self):
        for b,wanted in ((10,0),(12,1)):
            candidates=f.schedule(b,'OB')[1]
            l=w.layout(b)
            self.assertEqual(sum(l['moved'] in th.candidates(w.trace(z,l['rotors'][1]))
                                 for z in candidates),wanted)
        for z in th.CELLS:
            self.assertEqual(th.agreement(z,z),45)
            self.assertEqual(len(th.CUTS[z]),25)
            self.assertEqual(len({s for s in combinations(w.ALL,5) if w.side(s)==z}),2)
