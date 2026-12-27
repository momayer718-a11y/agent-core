"""Sealed outcomes are never fixtures. Construct actual opportunities and negative controls."""
import unittest

from . import test_work as ex, successors as s, prediction as pr, world as w, readout as rd


def simulated(all_connect=False):
    first=ex.example()
    for k,record in list(first.items()):
        c=record['case']
        if all_connect and c['seed']<=18 and c['task'][1] in w.CARRY:
            guess=pr.guess(record['view'])
            first[k]=ex.make(c,guess['word']+' '+guess['inside'],n=record['info']['seq'])
    fixtures={'13-MO':'01378 46','17-MB':'01234 14','10-RB':'07539 23','06-MO':'01345 01','16-MB':'01289 07'}
    if not all_connect:
        for k,word in fixtures.items():
            first[k]=ex.make(first[k]['case'],word,n=first[k]['info']['seq'])
    after={c['id']:ex.make(c,pr.guess(c['view'])['word'],n=n)
           for n,c in enumerate(w.wave(2,w.handover(2,first)),1)}
    return first,after


class Successors(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.h,cls.k=simulated()
        cls.d=s.scan(cls.h,cls.k)
        cls.p={v['id']:v for v in cls.d['pairs']}

    def test_different_pasts(self):
        self.assertTrue(self.p['13-MO']['strict_six'])
        self.assertEqual(self.p['13-MO']['strict'],'Y')
        self.assertTrue(self.p['06-MO']['locked'])
        self.assertFalse(self.p['06-MO']['strict'])
        self.assertTrue(self.p['17-MB']['created_six'])
        self.assertFalse(self.p['17-MB']['strict'])
        self.assertTrue(self.p['10-RB']['reverse_both'])
        self.assertFalse(self.p['10-RB']['created'])
        self.assertFalse(self.p['16-MB']['unique'])
        self.assertEqual(self.p['16-MB']['effect'],'neither')
        self.assertEqual(self.d['predictions']['all']['exact'],252)
        self.assertEqual(len(self.p),108)
        self.assertIn('13-MOV',s.detail(self.d))

    def test_one_miss_in_six(self):
        b,k=13,'13-RBN'
        modified=self.k.copy()
        modified[k]=ex.make(modified[k]['case'],rd.render(b,2,w.row(b)['novel']))
        p=next(q for q in s.scan(self.h,modified)['pairs'] if q['id']=='13-MO')
        self.assertTrue(p['strict_both'])
        self.assertEqual(p['n_hits'],1)
        self.assertFalse(p['strict_six'])
        modified[k]=ex.make(modified[k]['case'],None)
        p=next(q for q in s.scan(self.h,modified)['pairs'] if q['id']=='13-MO')
        self.assertTrue(p['strict_both'])
        self.assertFalse(p['strict_six'])
        self.assertEqual(p['n_hits'],0)

    def test_incomplete_opportunities(self):
        partial={k:v for k,v in self.k.items() if k.startswith('13-MO')}
        with self.assertRaises(ValueError):
            s.scan(self.h,partial)
        only=s.scan(self.h,partial,False)['pairs'][0]
        self.assertTrue(only['strict_both'])
        self.assertFalse(only['strict_six'])

    def test_automatic_chain(self):
        h,k=simulated(True)
        d=s.scan(h,k)
        for target,seeds in [('X',{5,9}),('Y',{13,16})]:
            q=d['groups']['FBO-RM'][target]
            self.assertEqual((q['strict'],q['six'],q['seeds'],q['whole']),(12,12,2,12))
            self.assertEqual({r['seed'] for r in d['pairs'] if r['strict']==target},seeds)
