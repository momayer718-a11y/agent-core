"""Run with python3 -B -m unittest test_delay in this directory."""

import json
import unittest
from copy import deepcopy

from corework.delay import routes


def trace(word, bits):
    groups = {".": [], "A": ["A"], "B": ["B"], "X": ["B", "A"]}
    return [{"active": list(groups[c]), "output": bit == "1"}
            for c, bit in zip(word, bits, strict=True)]


def answer(*pairs):
    return [{"resource": name, "lag": lag} for name, lag in pairs]


class RouteTests(unittest.TestCase):
    def test_one_tick_and_no_observed_source(self):
        self.assertEqual(routes(trace(".", "0"), 0), [])
        self.assertEqual(routes(trace(".", "1"), 0), [])
        self.assertEqual(routes(trace("A", "0"), 0), [])
        self.assertEqual(routes(trace("A", "1"), 0), answer(("A", 0)))
        self.assertEqual(routes(trace("X", "1"), 0), answer(("A", 0), ("B", 0)))

    def test_shifted_twin_and_limit(self):
        rows = trace("A.BA", "0010")
        self.assertEqual(routes(rows, 3), answer(("A", 2), ("B", 0)))
        self.assertEqual(routes(rows, 2), answer(("A", 2), ("B", 0)))
        self.assertEqual(routes(rows, 1), answer(("B", 0)))

    def test_negative_time_is_quiet(self):
        self.assertEqual(routes(trace(".A..", "1000"), 3), [])
        self.assertEqual(routes(trace("..A.", "0100"), 3), [])
        self.assertEqual(routes(trace("A...", "0001"), 3), answer(("A", 3)))

    def test_no_output_with_pending_work(self):
        rows = trace(".BA", "000")
        self.assertEqual(routes(rows, 2), answer(("A", 1), ("A", 2), ("B", 2)))
        self.assertEqual(routes(rows, 1), answer(("A", 1)))
        self.assertEqual(routes(rows, 0), [])
        self.assertEqual(routes(trace("A.A", "000"), 2), [])

    def test_every_observed_tick_and_right_boundary(self):
        self.assertEqual(routes(trace("A.A.", "0100"), 3), [])  # missing second output
        self.assertEqual(routes(trace("A...", "0101"), 3), [])  # extra output
        self.assertEqual(routes(trace("A.A.", "0110"), 3), [])  # same count, different gap
        self.assertEqual(routes(trace("A.AA", "0010"), 2), answer(("A", 2)))
        self.assertEqual(routes(trace("AAAA", "0111"), 3), answer(("A", 1)))

    def test_ascii_length_and_lexical_order(self):
        names = ["a", "A_", "A0", "A.", "A-", "A", "1", "Z", "r" + "1.-" * 21]
        result = routes([{"active": names, "output": True}], 0)
        self.assertEqual(result, answer(*[(name, 0) for name in sorted(names)]))

    def test_no_mutation_even_with_shared_objects(self):
        row = {"active": ["B", "A"], "output": True}
        rows = [row, row]
        old = deepcopy(rows)
        first = routes(rows, 1)
        self.assertEqual(rows, old)
        self.assertEqual(first, json.loads(json.dumps(first)))
        first[0]["lag"] = 3
        self.assertEqual(routes(rows, 1), answer(("A", 0), ("B", 0)))
        self.assertEqual(rows, old)
        self.assertTrue(all(type(d["lag"]) is int for d in routes(rows, 1)))

    def test_invalid_trace_and_limits(self):
        for batch in ([], None, {}, (), "A", 1, False, [None], [True], [[]], [{}]):
            with self.subTest(batch=batch), self.assertRaises(ValueError):
                routes(batch, 0)
        for lag in (-1, 2, 10**80, False, True, 1.0, "1", None, [], {}):
            with self.subTest(lag=lag), self.assertRaises(ValueError):
                routes(trace("A.", "01"), lag)

    def test_bad_last_row_cannot_be_skipped(self):
        bad = [{"active": []}, {"output": True}, {"active": [], "output": False, "other": 1}]
        bad.extend({"active": v, "output": False} for v in
                   (["A", "B", "A"], None, ("a",), {}, "a", True, 1))
        bad.extend({"active": [], "output": v} for v in (None, 0, 1, 1.0, "false", [], {}))
        for row in bad:
            with self.subTest(row=row), self.assertRaises(ValueError):
                routes([{"active": [], "output": True}, row], 1)

    def test_invalid_ids(self):
        for name in ("", "_a", "-a", ".z", " a", "z ", "z\n", "a:b", "a\x00b",
                     "A" * 65, "Ａ", "a１", "字", None, True, 0, 0.0, {}, []):
            with self.subTest(name=name), self.assertRaises(ValueError):
                routes([{"active": ["ok", name], "output": False}], 0)

    def test_long_sparse_horizon(self):
        rows = [{"active": [], "output": False} for _ in range(50000)]
        rows[0]["active"] = ["old"]
        for i in range(1, 10001):
            rows[i]["active"] = [f"r{i}"]
        rows[0]["output"] = True
        self.assertEqual(routes(rows, len(rows) - 1), answer(("old", 0)))
        rows[0]["output"] = False
        self.assertEqual(routes(rows, 100), [])

    def test_same_observation_can_hide_a_queue(self):
        # When B goes first in a tie, a shared worker can finish B,A,B,A.
        # A at zero lag is the only *fixed* explanation of those B returns.
        self.assertEqual(routes(trace("XBA..", "10100"), 4), answer(("A", 0)))


if __name__ == "__main__":
    unittest.main()
