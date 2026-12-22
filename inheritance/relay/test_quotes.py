import unittest
from dataclasses import asdict
from itertools import product
from tempfile import TemporaryDirectory

from agent_core import Halt, Store, sha

from . import live, paths, pricing, quote_proof, quotes


class Quotations(unittest.TestCase):
    def test_full_and_partial_price_tables(self):
        # Independent enumeration by composing full Boolean truth tables.
        rows = tuple(product((1, 2), repeat=3))
        domain = (1 << len(rows)) - 1
        selectors = [
            sum(1 << i for i, x in enumerate(rows) if x[j] == 1) for j in range(3)
        ]
        costs = {0: 0, domain: 0}
        for depth in range(1, 4):
            previous = tuple(costs)
            for column, a, b in product(selectors, previous, previous):
                costs.setdefault((a & column) | (b & ~column), depth)
        self.assertEqual(len(costs), 256)
        items = tuple("ABC")
        for flags in product((0, 1, 2), repeat=len(rows)):
            if not any(flags):
                continue
            known = sum(1 << i for i, x in enumerate(flags) if x)
            ones = sum(1 << i for i, x in enumerate(flags) if x == 1)
            table = {
                row: ("A",) if f == 1 else ("B",)
                for f, row in zip(flags, rows, strict=True)
                if f
            }

            def plan(prices, table=table):
                row = tuple(prices[x] for x in items)
                return {"steps": [{"cancel": list(table[row])}]}

            output = pricing.design(items, tuple(table), plan)
            self.assertEqual(
                output["worst"],
                min(c for mask, c in costs.items() if mask & known == ones),
            )
            self.assertTrue(quote_proof.check_tree(items, table, output))

    def test_nonadaptive_and_unknown_offer(self):
        w = paths.twins()[1]
        r = quotes.evaluate(w, quotes.PIVOT)
        self.assertEqual((r["adaptive"], r["fixed"]), (2, 3))
        self.assertEqual(r["tree"]["branches"]["7"], {"cancel": ["D"]})
        e = quotes.outside()
        self.assertFalse(e["old_tree_still_valid"])
        self.assertEqual(e["updated"]["tree"]["branches"]["7"]["ask"], "D")
        table = quote_proof.labels(w, quotes.PIVOT)
        self.assertFalse(
            quote_proof.check_tree(
                w.goal.items, table, {"worst": 2, "tree": {"cancel": ["D"]}}
            )
        )

    def test_composed_cost_and_invalidation(self):
        with TemporaryDirectory() as d:
            store = Store(d)
            registry = live.library(store)
            ids = live.seed(registry)
            key = quotes.enroll(store, ids["schedule"])
            w = paths.twins()[1]
            lib = quotes.catalog(store)[0]
            p = live.Permit("s", sha([sha(asdict(w)), quotes.PIVOT]), key, "quotes")
            with self.assertRaises(Halt):
                live.execute(
                    lib,
                    "denied",
                    "s",
                    w,
                    key,
                    "quotes",
                    lambda _: p,
                    offers=quotes.PIVOT,
                )
            with self.assertRaises(Halt):
                live.execute(
                    lib,
                    "changed",
                    "s",
                    w,
                    key,
                    "quotes",
                    lambda _: p,
                    offers=quotes.FOUR,
                )
            x = quotes.receive(store, key, "quote-one", w, quotes.PIVOT)
            self.assertEqual(x["invocations"].count(ids["schedule"]), 6)
            self.assertIn(ids["find"], x["invocations"])
            self.assertEqual(x["spent"], x["physical"])
            self.assertEqual(x["held"], 0)
            registry.withdraw(ids["find"], "withdrawal")
            with self.assertRaises(Halt):
                quotes.receive(store, key, "quote-one", w, quotes.PIVOT)

    def test_price_scope(self):
        w = paths.twins()[0]
        for problem in ((), ((True, 1, 1, 1),), ((1, 2),), ((1, 2, 3, 4),) * 25):
            with self.assertRaises(ValueError):
                quote_proof.validate(w.goal, problem)
        self.assertEqual(quote_proof.judge(w.goal, quotes.FOUR, [], {}), "unknown")
