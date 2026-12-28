from dataclasses import replace
from itertools import combinations, product
from random import Random
from unittest import TestCase

from .study import (
    Agenda,
    Cut,
    Goal,
    Manifest,
    baseline,
    bisect,
    derive,
    interruptions,
    peel,
    solve,
)


def pairs(g):
    if g.right:
        return set(product(range(*g.left), range(*g.right)))
    return set(combinations(range(*g.left), 2))


class RefinementTest(TestCase):
    def setUp(self):
        self.m = Manifest(tuple((i // 4, i) for i in range(64)), (0, 64))

    def test_all_small_geometries_and_cuts(self):
        spans = list(combinations(range(9), 2))
        goals = [Goal(x) for x in spans]
        goals.extend(Goal(x, y) for x in spans for y in spans if x[1] <= y[0])
        for g in goals:
            if g.rank < 2:
                continue
            for side, span in enumerate((g.left, g.right)):
                if not span:
                    continue
                for at in range(span[0] + 1, span[1]):
                    children = derive(g, Cut(side, at))
                    self.assertTrue(all(0 < c.rank < g.rank for c in children))
                    self.assertEqual(sum(c.rank for c in children), g.rank)
                    self.assertEqual(set().union(*map(pairs, children)), pairs(g))

    def test_random_order_against_full_enumeration(self):
        rng = Random(53)

        def propose(g):
            side = rng.choice([i for i, size in enumerate(g.sizes) if size > 1])
            a, b = g.right if side else g.left
            cut = Cut(side, rng.randrange(a + 1, b))
            return replace(cut, first=rng.randrange(len(derive(g, cut))))

        for _ in range(100):
            labels = [rng.randrange(128) for _ in range(20)]
            rows = tuple((x % 5, x) for x in labels)
            m = Manifest(rows, (1, 19))
            result = solve(m, m.allowed, propose)
            self.assertEqual(result["result"], baseline(rows, m.allowed)[0])
            if result["witness"]:
                i, j = result["witness"]
                self.assertTrue(1 <= i < j < 19)
                self.assertEqual(labels[i], labels[j])

    def test_bad_demand_keeps_obligation(self):
        for request in (
            Cut(1, 2),
            Cut(0, 0),
            Cut(0, 64),
            Cut(0, 8, 3),
            Cut(0, True),
            {"skip": "cross"},
            {"read": "secret"},
        ):
            run = Agenda(self.m, self.m.allowed)
            before = run.potential
            self.assertEqual(
                run.advance(self.m, lambda g, req=request: req)["result"], "unknown"
            )
            self.assertEqual(run.potential, before)
            self.assertEqual(run.advance(self.m)["result"], "absent")

    def test_scope_and_snapshot_on_every_reentry(self):
        m = replace(self.m, allowed=(0, 16))
        self.assertEqual(solve(m, (0, 17))["reason"], "out of scope")
        table = {}
        run = Agenda(m, (0, 16), table=table)
        run.advance(m, limit=10)
        for changed in (
            replace(m, epoch=2),
            replace(m, policy="v2"),
            replace(m, tenant="other"),
            replace(m, principal="other"),
            replace(m, purpose="other"),
            replace(m, allowed=(0, 8)),
        ):
            self.assertEqual(run.advance(changed)["reason"], "stale")
        self.assertEqual(run.advance(m)["result"], "absent")
        self.assertEqual(solve(m, (0, 16), table=table)["hits"], 1)
        changed = replace(m, rows=(m.rows[1],) + m.rows[1:])
        self.assertEqual(solve(changed, (0, 16), table=table)["witness"], (0, 1))

    def test_partial_witness_only_proves_ancestors(self):
        m = Manifest(((0, 0), (0, 0), (0, 2), (0, 3)), (0, 4))
        table = {}
        self.assertEqual(solve(m, m.allowed, table=table)["witness"], (0, 1))
        sibling = solve(m, (2, 4), table=table)
        self.assertEqual(sibling["result"], "absent")
        self.assertEqual(sibling["probes"], 1)

    def test_progress_even_with_changed_worker(self):
        run = Agenda(self.m, self.m.allowed)
        steps = 0
        while run.potential:
            before = run.potential
            row = run.advance(self.m, peel if steps % 2 else bisect, limit=1)
            self.assertLess(run.potential, before)
            steps += 1
        self.assertEqual(row["result"], "absent")
        result = interruptions(self.m)
        self.assertEqual(result["answers_only"]["probes"], 0)
        for k in ("switch", "agenda"):
            self.assertEqual(result[k]["result"], "absent")
            self.assertEqual(result[k]["probes"], 96)

    def test_wrong_partition_is_an_actual_false_negative(self):
        m = Manifest(((0, 9), (1, 9)), (0, 2))
        table = {}
        self.assertEqual(solve(m, m.allowed, table=table)["result"], "absent")
        self.assertEqual(
            solve(m, m.allowed, table=table, prune=False)["result"], "found"
        )
