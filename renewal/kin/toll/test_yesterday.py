"""Positive and negative examples of fixing a score and copying a mistake. No visitor data."""
from itertools import combinations
import unittest
from . import yesterday as y, world as w
from .test_children import examples
from .test_cost import action,fabricated


def five(c):
    return ''.join(c['view']['contacts'])[:5]


def wrong(c):
    a,b,d,e=c['view']['contacts']
    one=min(set(c['view']['letters'])-set(a+b+d+e))
    return [a+b+one],five(c)


class Mistakes(unittest.TestCase):
    def test_content_versus_form(self):
        _,h=examples(wrong)
        def response(c):
            prior=c['id'][:-1]
            if c['task'][-1]=='P':
                return [],action(c,w.decode(prior,h[prior]))
            return [],five(c)
        h3=fabricated(w.wave(3,w.handover(3,h)),response)
        d=y.gather(h,h3)
        self.assertEqual((d['losses'],d['witness'],d['copied']),(72,72,72))
        self.assertTrue(0<d['necessary']<72)
        totals=d['totals']['全部失分']
        self.assertEqual((totals['P']['same'],totals['P']['repeated']),(72,0))
        self.assertEqual((totals['U']['same'],totals['U']['repeated']),(0,72))
        self.assertTrue(y.files(h) and y.files(h,h3))

    def test_perfect_replacements(self):
        _,h=examples(wrong)
        for row in y.gather(h)['rows']:
            b=row['b']
            names=w.layout(b)['names'][2]
            rotor=[names[i] for i in w.layout(b)['rotors'][2]]
            printed=row['answer']
            seen=[]
            for z in combinations(w.ABC[2],5):
                if 'L' not in z or any((a in z)!=(b in z) for a,b in row['display']):
                    continue
                count=0
                for flag in (True,False):
                    subset=[c for c in rotor if (c in z)==flag]
                    count+=sum((subset[j] in printed)==(subset[j+1] in printed) for j in (0,2))
                seen.append(count)
            self.assertEqual(len(seen),6)
            self.assertEqual(sorted(seen),sorted(row['held']))

    def test_no_opportunity(self):
        _,h=examples()
        self.assertEqual(y.gather(h)['best'],72)
        blank=lambda c:([],None)
        _,h=examples(blank)
        t=fabricated(w.wave(3,w.handover(3,h)),blank)
        d=y.gather(h,t)
        self.assertEqual((len(d['skips']),d['losses']),(72,0))
        self.assertTrue(y.files(h) and y.files(h,t))
        _,h=examples(wrong)
        t=fabricated(w.wave(3,w.handover(3,h)),blank)
        for q in y.gather(h,t)['totals']['全部失分'].values():
            self.assertEqual((q['skipped'],q['same'],q['repair']),(72,0,0))
