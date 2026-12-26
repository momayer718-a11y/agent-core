"""Cross-checks for archival geometry, exact intervention counts, and legal twins."""
from collections import Counter
from fractions import Fraction as F
from itertools import combinations
from math import comb
from statistics import mean
import unittest

from . import criteria, evidence, relocate, tail, twins
from . import review as r


class ExactCounts(unittest.TestCase):
    def test_exhaustive_small_sets(self):
        # Small finite sets exercise the counting identity, including empty
        # and full variable sets. They do not call the world or an agent.
        order = (2, 5, 3, 0, 6, 4, 1)
        source = {2, 0, 1}
        for fixed in (set(), {5}, {1, 4}):
            for zone in (set(), {0, 2}, {0, 2, 3, 6}):
                for k in range(len(zone)+1):
                    for need in range(1, len(order)-len(fixed)-k+1):
                        totals = Counter()
                        counts = Counter({p: 0 for p in order})
                        for alt in combinations(zone, k):
                            selected = [p for p in order if p not in fixed and p not in alt][:need]
                            counts.update(selected)
                            totals[len(source.intersection(selected))] += 1
                        self.assertEqual(relocate.distribution(order, fixed, zone, k, source, need), totals)
                        self.assertEqual(relocate.marginals(order, fixed, zone, k, need), dict(counts))

    def test_invalid_partitions_and_no_denominator(self):
        for fixed, zone, k in [({2}, {2}, 0), (set(), {0}, 2), (set(), {5}, 0)]:
            with self.assertRaises(ValueError):
                relocate.distribution((0, 1, 2), fixed, zone, k, {1}, 1)
        with self.assertRaises(ValueError):
            tail.bias(set(), {2}, {2})
        self.assertEqual(tail.dominant({0, 99}), 'LRTB')
        self.assertEqual(tail.dominant({0, 10, 20, 91}), 'L')


class EmptySiteTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.h, atlas = r.book.replay(), r.atlas_masks()
        r.verify_sources(cls.h, atlas)
        cls.rows = tail.pairs(cls.h, atlas)
        cls.steps = relocate.steps(cls.h)

    def test_all_unreachable_even_if_first_fifty_blocked(self):
        for v in self.rows:
            s, g = v.block-1, v.gen
            order = tail.weather(s, g)
            b = self.h[v.d.name]
            self.assertEqual(r.crop(b, order[:50]), frozenset(order[50:68]))
            z = tail.guaranteed(s, g)
            self.assertEqual(len(z), 32)
            self.assertTrue(0 < v.inside < 32)
            self.assertFalse(z & (r.fruits(b) | r.fruits(self.h[v.s.name])))

    def test_four_times(self):
        agg = [tail.summary(self.rows, g) for g in tail.TIMES]
        self.assertEqual([evidence.percent(v[3]) for v in agg], ['-42.29', '+20.55', '-19.50', '+13.32'])
        self.assertEqual([evidence.percent(v[6]) for v in agg], ['-69.80', '+37.86', '-27.12', '+26.33'])
        self.assertEqual([v[5] for v in agg], [(8, 24, 0), (22, 10, 0), (12, 18, 2), (21, 11, 0)])
        actual, geom = (set(b for b, signs in tail.cycles(self.rows, field).items() if signs == '-+-+')
                        for field in ('diff', 'geometry'))
        self.assertEqual(actual, {1, 3, 4, 5, 9, 20, 25, 27, 28, 31, 32})
        self.assertEqual(geom, {4, 18, 20, 26})
        self.assertEqual(actual & geom, {4, 20})
        with self.assertRaises(ValueError):
            tail.cycles(self.rows[:-1])

    def test_sensitivity(self):
        for g in tail.TIMES:
            rows = [v for v in self.rows if v.gen == g]
            for cost in (0, 1):
                self.assertGreater((-1)**g * mean(v.diff for v in rows if v.charge == cost), 0)
            for omit in rows:
                self.assertGreater((-1)**g * mean(v.diff for v in rows if v != omit), 0)
        self.assertEqual([mean(v.d.fruit_in-v.s.fruit_in for v in self.rows if v.gen == g)
                          for g in tail.TIMES], [F(-131, 16), F(141, 32), F(-9, 4), F(17, 8)])

    def test_fruit_counts_and_actual_forks(self):
        self.assertEqual(len(self.steps), 96)
        self.assertEqual([relocate.summary(self.steps, j)[7] for j in (1, 2, 3)],
                         [(23, 9, 0), (9, 22, 1), (25, 5, 2)])
        self.assertEqual(sum(len(t.counts) > 1 for t in self.steps), 93)
        self.assertEqual({t.name for t in self.steps if t.delta == 0}, {'01-D3', '02-D2', '19-D3'})
        self.assertEqual(sum(all(t.delta*(-1)**j > 0 for j, t in enumerate(self.steps[i:i+3]))
                             for i in range(0, 96, 3)), 17)
        p = next(s for s in self.steps if s.name == '02-D1')
        self.assertEqual((p.actual, p.average, p.k, p.counts[18]), (18, F(27, 2), 14, 134596))
        self.assertEqual(sum(p.counts.values()), comb(32, 14))
        self.assertEqual(len(r.picks(self.h[p.following])), 5)
        with self.assertRaises(ValueError):
            relocate.evaluate(self.h, 0, 4)

    def test_same_harvest_not_just_same_pay(self):
        eligible = [v for v in self.h.values() if v['case']['gen'] < 4]
        self.assertEqual((len(eligible), sum(bool(v['tests']) for v in eligible),
                          sum(len(v['tests']) for v in eligible)), (416, 333, 792))
        a, b = twins.twin_actions(self.h)
        self.assertEqual((a.key, a.earlier, a.trial, a.opened_only, a.trial_only),
                         ('15-D2', 3, 4, (58, 59, 69), (74, 76, 78)))
        self.assertEqual((b.key, b.earlier, b.trial, b.opened_only, b.trial_only),
                         ('21-R3', 4, 5, (75, 95, 97), (11, 13, 33)))
        self.assertEqual(twins.effects(self.h, a, '15-D3'), ((78,), (80,), 3, 3, 14, 15))
        self.assertEqual(twins.effects(self.h, b, '21-R4'), ((), (), 12, 12, 15, 15))
        self.assertEqual(set(a.opened_only), criteria.LEFT)
        self.assertEqual(set(a.trial_only)-criteria.CUES, criteria.RIGHT)
        old = r.fruits(self.h['15-D3'])
        other = r.crop(self.h['15-D3'], self.h[a.key]['tests'][a.trial-1]['picks'])
        self.assertEqual(old ^ other, criteria.CUES)
        self.assertEqual(len(old & other), 17)
        self.assertFalse((old | other) & (criteria.LEFT | criteria.RIGHT))
        with self.assertRaises(ValueError):
            twins.effects(self.h, a, '21-R4')

    def test_published_outputs(self):
        self.assertEqual(''.join(evidence.ledger(self.rows, self.steps)), (r.HERE/'tail.jsonl').read_text())
        self.assertEqual(evidence.table(self.rows, self.steps, self.h), (r.HERE/'TAIL.md').read_text())


if __name__ == '__main__':
    unittest.main()
