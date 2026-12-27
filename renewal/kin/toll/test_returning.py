"""Check future availability with an independently encoded conditional menu."""
import unittest
from . import returning as r, pages, independent as alt, world as w, readout as ro
from .test_cost import fabricated,action


class Opportunity(unittest.TestCase):
    def test_records(self):
        h=pages.replay(1)
        table=r.gather(h)
        self.assertEqual(len(table),72)
        self.assertEqual(sum(q['via']>0 for q in table),15)
        self.assertEqual(sum(q['via'] for q in table),24)
        self.assertEqual(sum(q['recipe_final'] for q in table),0)
        for row in table:
            key=row['key']
            l=w.layout(row['b'])
            first=alt.links(w.outcome(row['b'],h[key]))
            target=alt.canonical(w.target(row['b'],key[-1]))
            self.assertNotIn(target,alt.candidates(first))
            options={}
            for v in alt.HALVES:
                proof=alt.emit(v,l['rotors'][2])
                if alt.MASK[target]&proof==proof:
                    options[v]=4-(first&alt.MASK[v]).bit_count()
            self.assertEqual(options,{alt.canonical(q['z']):q['price'] for q in row['choices']})

    def test_indirect(self):
        h=pages.replay(1)
        def simple(c):
            return [],action(c,ro.parse(c['seed'],c['gen'],c['view'])[1]['12'])
        y=fabricated(w.wave(2,w.handover(2,h)),simple)
        z=fabricated(w.wave(3,w.handover(3,y)),simple)
        q=r.gather(h,y,z)
        self.assertEqual(sum(t['indirect'] for t in q),6)
        self.assertEqual(sum(t['P']['goal'] or t['U']['goal'] for t in q),0)
        self.assertTrue(r.files(h,y))
        self.assertTrue(r.files(h,y,z))
        y=fabricated(w.wave(2,w.handover(2,h)),lambda c:([],None))
        self.assertFalse(any(t['indirect'] for t in r.gather(h,y)))
