"""Independent incidence coding. Exhaust all 5,040 renamings without degree sorting."""
from collections import defaultdict
from functools import lru_cache
from itertools import combinations, permutations
import unittest

from . import meetings as m, oracle as o, graphs as g


@lru_cache(None)
def maps():
    return tuple(tuple(1<<(max(i,j)*7+min(i,j)) for i,j in combinations(order,2))
                 for order in permutations(range(7)))


def iso_mask(edges):
    idx=[i for i,u in enumerate(combinations(range(7),2)) if u in edges]
    return min(sum(perm[k] for k in idx) for perm in maps())


class Check(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data=m.analyze()

    def test_independent_orbits(self):
        a,b=defaultdict(set),defaultdict(set)
        # Form a clique of incident records separately for each old vertex.
        for record in self.data['rows']:
            cable=o.shape(record['kind'])
            seen=set()
            for old in range(8):
                subset=[i for i,edge in enumerate(cable) if old in edge]
                seen.update(combinations(subset,2))
            self.assertEqual(tuple(sorted(seen)),record['meets'])
            self.assertEqual(len(seen),sum(x*(x-1)//2 for x in g.degree(cable)))
            for raw,view in [(seen,record['key'])]+[
                    (seen-{drop},k) for drop,k in zip(sorted(seen),record['erased'],strict=True)]:
                mask=iso_mask(raw)
                a[mask].add(view)
                b[view].add(mask)
        self.assertTrue(all(len(v)==1 for v in list(a.values())+list(b.values())))
        self.assertEqual(set(b),set(self.data['full'])|set(self.data['weak']))

    def test_deletion(self):
        z=self.data['stats']
        self.assertEqual((z['legal']['known'],z['legal']['robust']),(62,3))
        self.assertEqual((z['visits']['known'],z['visits']['robust']),(48,0))
        self.assertEqual((z['visits']['restored'],z['visits']['total']),(113,414))
        self.assertEqual([len(x['markets']) for x in sorted(self.data['collisions'],
                         key=lambda row:len(row['markets']))],[45,48])
        for v in self.data['rows']:
            for t in v['competitors']:
                other=next(q for q in self.data['rows'] if q['kind']==t)
                self.assertIn(v['kind'],other['competitors'])
                self.assertEqual(v['total'],other['total'])
