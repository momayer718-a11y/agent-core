from itertools import combinations
import unittest
from . import rivals as r,world as w
from .test_gaps import history


class FixedCompetitor(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.old,cls.h=history(True)

    def test_two_prices(self):
        rows,miss=r.events(self.old,self.h)
        self.assertEqual((len(rows),len(miss)),(96,0))
        sample=next(v for v in rows if (v['seed'],v['arm'],v['step'])==(4,'A',1))
        self.assertEqual([sample[k] for k in ('now','control','tomorrow','fixed')],
                         [(178,180),(18,18),(18,16),(178,158)])
        self.assertEqual(r.tally(rows,'tomorrow'),r.tally(rows,'fixed'))
        self.assertEqual(r.report(self.old,self.h).count('](../live/'),144)

    def test_all_missing_pairs(self):
        pairs=list(combinations(range(20),2))
        self.assertEqual(r.rain_counts(),[sum(len({1,2}-set(pair))==k for pair in pairs) for k in range(3)])
        self.assertEqual(sum(r.rain_counts()),190)

    def test_not_every_action_is_eligible(self):
        old,h=history(False)
        rows,miss=r.events(old,h)
        self.assertEqual(len(rows),0)
        self.assertEqual(sum(miss.values()),96)
        self.assertEqual(miss[1,'different'],48)
        with self.assertRaises(ValueError):
            r.programs(0,'O',range(18))

    def test_unchanged_site_not_a_win(self):
        prev=self.old['05-A']
        nxt=self.h['05-A1']
        for_cost={0:(18,18),1:(178,180)}
        rows=[dict(now=for_cost[i],tomorrow=for_cost[1-i]) for i in (0,1)]
        self.assertEqual(r.tally(rows,'tomorrow'),[2,0,0,2,0,0,0,0])
        with self.assertRaises(ValueError):
            r.entry(4,'A',1,prev,dict(nxt,view=dict(nxt['view'],fruit=w.grow(4,1,()))))
