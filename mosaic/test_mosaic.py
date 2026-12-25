import itertools
from collections import Counter
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
import tempfile
import unittest

from . import cut, door, host, measure


class TestWorld(unittest.TestCase):
    def test_orthogonal(self):
        goals=Counter()
        for i in host.ISLANDS:
            w=host.world(i)
            goals[w.want,w.same]+=1
            for part in [measure.MARKED,measure.NEW]:
                for s,t in itertools.combinations(w.signs.values(),2):
                    self.assertEqual(sum(s[j] for j in part),0)
                    self.assertEqual(sum(t[j] for j in part),0)
                    self.assertEqual(measure.raw(s,t,part),4)
            for a in host.ARMS:
                rows=host.render(i,0,a)['surface']
                self.assertEqual(Counter(r[2] for r in rows),
                                 {'·':16} if a=='B' else {'·':8,'阳':4,'阴':4})
            self.assertEqual(len(set(tuple(host.addresses(i,g)) for g in range(3))),3)
        self.assertEqual(list(goals.values()),[3]*4)
        lanes=[host.lane(i,g,a) for g in range(3) for i,a in host.order(g)]
        self.assertEqual(len(set(lanes)),180)

    def test_visibility(self):
        for i in host.ISLANDS:
            sample=host.rng(i,'test').sample(host.SITES,16)
            burn=sample[:8]
            a=host.render(i,1,'T',burn)
            self.assertEqual(set(a),{'ash','want'})
            self.assertEqual(a,host.render(i,1,'B',burn[::-1]))
            self.assertEqual({host.addresses(i,1)[j-1] for j in a['ash']},set(burn))
            b=host.render(i,2,'X',sample)
            self.assertEqual(set(b),{'links'})
            for j in host.SITES:
                rotated=sample[j:]+sample[:j]
                self.assertEqual(b,host.render(i,2,'Y',rotated[::-1]))
            self.assertTrue(all(len(q)==2 for q in b['links']))
            self.assertTrue(all(q+1 in b['links'][j-1] for q,ns in enumerate(b['links']) for j in ns))

    def test_exact_null(self):
        p=host.world(0).signs['T']
        for mask in (measure.MARKED,host.SITES):
            actual=measure.mean(measure.fit(measure.marks(sub),p,mask)
                                for sub in itertools.combinations(host.SITES,8))
            self.assertAlmostEqual(measure.chance(len(mask)),actual)
        self.assertEqual(measure.flip_reference([1,1,0]),(0.25,0.5))

    def test_arc(self):
        for i in range(100):
            v=host.rng(i).sample(host.SITES,16)
            c=cut.variants(i,v)
            a=set(c[0][::2])
            for l,change in [(7,0),(8,8)]:
                self.assertEqual(len(cut.edges(v)-cut.edges(c[l])),2)
                d=len(a.symmetric_difference(c[l][::2]))
                self.assertEqual(min(d,16-d),change)
                self.assertEqual(sorted(c[l]),list(host.SITES))

    def test_bad_moves(self):
        ok=[str(i+1) for i in range(8)]
        for view in ({'surface':[]},{'links':[]}):
            self.assertEqual(door.submit(view,ok),list(range(1,9)))
            for wrong in [ok[:-1],ok+['16'],ok[:-1]+['1'],['0']+ok[1:],ok[1:]+['17'],ok[1:]+['!']]:
                with self.assertRaises(ValueError):
                    door.submit(view,wrong)
        with self.assertRaises(ValueError):
            door.submit({'ash':[]},ok)
