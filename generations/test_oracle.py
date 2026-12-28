"""Standalone regression checks with an independent per-order exhaustive search."""

import copy
import itertools
import random
import unittest
from collections import Counter

if __package__:
    from .oracle import best, evaluate
else:
    from oracle import best, evaluate


def _mode(points, **use):
    return {"points": points, "use": use}


def _order(site, **modes):
    return {"site": site, "modes": modes}


def _exhaustive(doc):
    """Enumerate every assignment without search bounds or link grouping."""
    choices = [
        [None] + [(key, name, data) for name, data in order["modes"].items()]
        for key, order in doc["orders"].items()
    ]
    capacity = Counter(doc["stock"])
    for trial in itertools.product(*choices):
        used = Counter()
        plan = {}
        score = 0
        for selection in trial:
            if selection is None:
                continue
            key, name, mode = selection
            plan[key] = name
            score += mode["points"]
            used.update(mode["use"])
        if used <= capacity:
            for a, b, adjustment in doc.get("links", []):
                if {a, b} <= plan.keys():
                    score += adjustment
            yield score, plan


class OracleTests(unittest.TestCase):
    def test_against_exhaustive_search(self):
        rng = random.Random(94200)
        for case in range(72):
            with self.subTest(case=case):
                # Include large capacities to exercise rounded upper bounds.
                scale = 307 if case % 5 == 0 else 1
                dims = "abc"[: rng.randint(1, 3)]
                stock = {r: scale * rng.randrange(6) for r in dims}
                orders = {}
                for i in range(1 + case % 6):
                    modes = {}
                    for name in "ABC"[: rng.randint(1, 3)]:
                        usage = {
                            r: scale * rng.randrange(4) + rng.randrange(2)
                            for r in dims
                            if rng.random() < 0.65
                        }
                        modes[name] = _mode(rng.randint(-12, 20), **usage)
                    orders[str(i)] = _order(i % 2, **modes)
                keys = list(orders)
                rng.shuffle(keys)
                doc = {"stock": stock, "orders": orders}
                if case % 4:
                    doc["links"] = [
                        [x, y, rng.randint(-30, 30)]
                        for x, y in zip(keys[::2], keys[1::2])
                    ]
                original = copy.deepcopy(doc)
                score, plan = best(doc)
                expected = 0
                for value, candidate in _exhaustive(doc):
                    self.assertEqual(evaluate(doc, candidate), value)
                    expected = max(expected, value)
                self.assertEqual(score, expected)
                self.assertEqual(evaluate(doc, plan), expected)
                self.assertEqual(doc, original)

    def test_negative_individuals_and_free_options(self):
        doc = {
            "stock": {},
            "orders": {
                "x": _order("a", A=_mode(-3)),
                "y": _order("b", B=_mode(-4)),
                "z": _order("b", C=_mode(-7)),
            },
            "links": [["y", "x", 19]],
        }
        self.assertEqual(evaluate(doc, {}), 0)
        self.assertEqual(evaluate(doc, {"x": "A"}), -3)
        self.assertEqual(evaluate(doc, {"x": "A", "y": "B"}), 12)
        self.assertEqual(best(doc), (12, {"x": "A", "y": "B"}))
        del doc["links"]
        self.assertEqual(best(doc), (0, {}))
        self.assertEqual(best({"stock": {}, "orders": {}}), (0, {}))

    def test_shared_stock_and_penalty(self):
        doc = {
            "stock": {"r": 2},
            "orders": {
                "a": _order("east", A=_mode(11, r=2), B=_mode(8, r=1)),
                "b": _order("west", A=_mode(10, r=1)),
                "c": _order("west", A=_mode(6, r=1)),
            },
            "links": [["a", "b", -7]],
        }
        self.assertEqual(evaluate(doc, {"a": "B", "b": "A"}), 11)
        self.assertEqual(best(doc), (16, {"b": "A", "c": "A"}))
        for invalid in (
            {"a": "A", "b": "A"},
            {"a": "bad"},
            {"other": "A"},
            {"a": ["A", "B"]},
            {"a": None},
            {"a": False},
            {1: "A"},
            None,
            [],
            [("a", "A"), ("a", "B")],
        ):
            with self.subTest(plan=invalid), self.assertRaises(ValueError):
                evaluate(doc, invalid)

    def test_invalid_data_even_if_skipped(self):
        orders = {"a": _order("x", A=_mode(7, r=1))}
        docs = [
            None,
            {},
            {"stock": {"r": -1}, "orders": orders},
            {"stock": {"r": True}, "orders": orders},
            {"stock": {"r": 2}, "orders": {"a": {}}},
            *[
                {"stock": {"r": 2}, "orders": {"a": _order("x", A=mode)}}
                for mode in (
                    _mode(True),
                    _mode(2.5),
                    _mode(7, s=1),
                    _mode(7, r=-1),
                    _mode(7, r=True),
                    _mode(7, r=1.5),
                    {"points": 7},
                )
            ],
            *[
                {"stock": {"r": 2}, "orders": orders, "links": links}
                for links in (None, [["a", "b", 1]], [["a", "a", 1]], [["a", 1]])
            ],
        ]
        for doc in docs:
            with self.subTest(doc=doc):
                with self.assertRaises(ValueError):
                    best(doc)
                with self.assertRaises(ValueError):
                    evaluate(doc, {})

    def test_eighteen_orders_with_six_resources(self):
        doc = {"stock": dict.fromkeys("abcdef", 2), "orders": {}, "links": []}
        for i, r in enumerate(doc["stock"]):

            def option(points, units, resource=r):
                return _mode(points, **{resource: units})

            doc["orders"][r + "x"] = _order("east", A=option(9, 1), B=option(10, 2))
            doc["orders"][r + "y"] = _order("west", A=option(8, 1), B=option(12, 2))
            doc["orders"][r + "z"] = _order("east", A=option(18, 2), B=option(30, 3))
            doc["links"].append([r + "x", r + "y", 20 if i % 2 else -13])
        score, plan = best(doc)
        self.assertEqual(score, 3 * 37 + 3 * 18)
        self.assertEqual(evaluate(doc, plan), score)


if __name__ == "__main__":
    unittest.main()
