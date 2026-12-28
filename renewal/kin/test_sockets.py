"""Small, enumerated reference for anonymous rank constraints with partially shared labels."""
from itertools import product, permutations
from functools import lru_cache
import unittest

from . import oracle as o, sockets as s


class Partial(unittest.TestCase):
    def test_partial_permutations(self):
        jobs=(((0,1),(1,2),(2,4)),((1,3),(3,4)),((2,4),(5,6)),((0,1),(3,6)))
        candidates=[o.shape(key) for key in ('05.15.26.36.47.57.67','16.27.34.36.47.56.57')]
        for lost in [(),(1,4),(0,2,3),(1,3,6)]:
            @lru_cache(None)
            def pool(job):
                out={}
                for n,q in enumerate(candidates):
                    y=o.score(q,job)
                    out[y]=out.get(y,0)|(1<<n)
                return out
            # Independently swap ports on the cable, not on the task. Try all possible score tuples.
            attainable=set()
            for q in candidates:
                alt=[]
                for p in permutations(lost):
                    mapping=dict(zip(lost,p))
                    alt.append(tuple((mapping.get(a,a),mapping.get(b,b)) for a,b in q))
                options=[{o.score(cable,job) for cable in alt} for job in jobs]
                for scores in product(*options):
                    ranks=sorted(set(scores))
                    attainable.add(tuple(ranks.index(value) for value in scores))
            checks=0
            for order in product(range(4),repeat=4):
                if set(order)!=set(range(max(order)+1)):
                    continue
                groups=[[job for i,job in zip(order,jobs) if i==r] for r in range(max(order)+1)]
                self.assertEqual(order in attainable,s.attainable(groups,lost,pool))
                checks+=1
            self.assertEqual(checks,75)

    def test_count_permutations(self):
        job=((0,3),(1,4),(2,5))
        self.assertEqual(len(s.aliases(job,(0,1,2))),6)
        self.assertEqual(len(s.aliases(job,(6,7))),1)
        self.assertEqual(s.aliases(job,()),[job])
