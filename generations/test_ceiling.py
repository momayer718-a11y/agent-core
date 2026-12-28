"""Tiny, exhaustive comparisons for the two-seat evaluator."""

import unittest
from itertools import product
from random import Random

from .ceiling import _solver


class TestCeiling(unittest.TestCase):
    def test_every_commitment(self):
        rng = Random(45472)
        for case in range(128):
            stock = {"hours": rng.randint(0, 5), "space": rng.randint(0, 5)}
            orders = {}
            for key, site in zip("abcd", ("oak", "bay", "ash", "elm")):
                modes = {
                    mode: {
                        "points": rng.randint(-2, 10),
                        "use": {k: rng.randint(0, 3) for k in stock},
                    }
                    for mode in "AB"
                }
                orders[key] = {"site": site, "modes": modes}
            links = [(*rng.sample("abcd", 2), rng.randint(-7, 8)) for _ in range(5)]
            plans, other, evaluate = _solver(
                {"stock": stock, "orders": orders, "links": links}
            )
            actual = {p: v for (*_, p), v in zip(plans, evaluate(other), strict=True)}
            expected = {}
            for names in product(("", "A", "B"), repeat=4):
                chosen = {k: v for k, v in zip("abcd", names) if v}
                rows = [orders[k]["modes"][v] for k, v in chosen.items()]
                if any(
                    sum(row["use"][k] for row in rows) > value
                    for k, value in stock.items()
                ):
                    continue
                score = sum(row["points"] for row in rows) + sum(
                    delta for a, b, delta in links if a in chosen and b in chosen
                )
                key = tuple((k, v) for k, v in chosen.items() if k in "ab")
                expected[key] = max(score, expected.get(key, score))
            self.assertEqual(len(plans), len(expected), case)
            self.assertEqual(actual, expected, case)
