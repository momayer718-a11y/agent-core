"""Run with python -B -m unittest test_signals in this directory."""

import json
import unittest
from copy import deepcopy

from corework.signals import suggest


def trace(run, reads=(), changed=()):
    return {"run": str(run), "reads": list(reads), "changed": list(changed)}


class SignalsTests(unittest.TestCase):
    def test_empty_and_no_cooccurrence(self):
        for batch in ([], [trace(0)], [trace(0, "a"), trace(1, "", "x")]):
            self.assertEqual(suggest(batch), [])

    def test_one_sighting_has_no_comparison(self):
        self.assertEqual(suggest([trace(0, "r", "y")]), [
            {"resource": "r", "item": "y", "support": 1,
             "read_only": 0, "change_only": 0, "neither": 0,
             "twins": 0, "rise": 0, "fall": 0, "flat": 0, "mixed": 0}
        ])

    def test_same_runs_and_roles(self):
        rows = [trace(7, "bAAb", "bAA"), trace(8, "bA", "b"), trace(9)]
        out = suggest(rows)
        self.assertEqual([(r["resource"], r["item"], r["support"]) for r in out],
                         [("A", "A", 1), ("A", "b", 2), ("b", "A", 1), ("b", "b", 2)])
        for candidate in out:
            self.assertEqual(candidate["twins"], 1)
            self.assertEqual(sum(candidate[k] for k in ("rise", "fall", "flat", "mixed")), 0)
        # A single unchanged run separates resources with equal changed histories.
        rows.append(trace(10, "A"))
        self.assertEqual([r["twins"] for r in suggest(rows)], [0] * 4)

    def test_count_runs_and_count_contexts_separately(self):
        cases = [("", ""), ("R", "x"), ("B", "x"), ("BR", ""),
                 ("C", "x"), ("CR", "x"), ("D", ""), ("DR", ""),
                 ("E", ""), ("E", "x"), ("ER", "x"),
                 ("F", "x"), ("FR", ""), ("FR", "x"), ("GR", "x")]
        rows = [trace(i, *pair) for i, pair in enumerate(cases)]
        value = next(r for r in suggest(rows) if r["resource"] == "R")
        self.assertEqual(value, {
            "resource": "R", "item": "x", "support": 5, "read_only": 3,
            "change_only": 4, "neither": 3, "twins": 0,
            "rise": 1, "fall": 1, "flat": 2, "mixed": 2,
        })

    def test_consistent_repeats_do_not_multiply_contrasts(self):
        rows = [trace(i, "ra", "x") for i in range(50)]
        rows.extend(trace(50 + i, "a") for i in range(70))
        value = suggest(rows)[1]
        self.assertEqual((value["support"], value["rise"], value["mixed"]), (50, 1, 0))

    def test_multiple_items_same_group(self):
        rows = [trace(0), trace(1, "a", "xy"), trace(2, "a", "x"),
                trace(3, "a", "xy"), trace(4, "b", "z")]
        stats = {(r["resource"], r["item"]): (r["rise"], r["mixed"]) for r in suggest(rows)}
        self.assertEqual(stats, {("a", "x"): (1, 0), ("a", "y"): (0, 1), ("b", "z"): (1, 0)})

    def test_permutations_immutability_and_fresh_output(self):
        rows = [trace(8, "AB", "cb"), trace(3, "A", "c"), trace(1, "B", "b"), trace(4)]
        old = deepcopy(rows)
        baseline = suggest(rows)
        self.assertEqual(rows, old)
        reversed_rows = [trace(r["run"], r["reads"][::-1], r["changed"][::-1])
                         for r in reversed(rows)]
        self.assertEqual(suggest(reversed_rows), baseline)
        self.assertEqual(json.loads(json.dumps(baseline)), baseline)
        baseline[0]["support"] = -1
        self.assertGreater(suggest(rows)[0]["support"], 0)
        self.assertEqual(rows, old)

    def test_ids_and_order(self):
        longest = "9" + ".-_" * 21
        names = ["A.", "a", "Z", "A-", "A_", longest, "0", "A"]
        out = suggest([trace(longest, names, [longest])])
        self.assertEqual([r["resource"] for r in out], sorted(names))
        for row in out:
            self.assertEqual(row["twins"], len(names) - 1)

    def test_invalid_ids_in_each_position(self):
        for value in ("", " A", "A ", "a\n", "a\x00", "_a", "-b", ".c", "a/b",
                      "Ａ", "1２", "é", "x" * 65, False, 1, 0.5, None, [], {}):
            for key in ("run", "reads", "changed"):
                bad = trace(2, "A", "x")
                bad[key] = value if key == "run" else ["valid", value]
                with self.subTest(value=value, field=key):
                    with self.assertRaises(ValueError):
                        suggest([trace(1, "A", "x"), bad])

    def test_bad_records_and_run_collisions(self):
        ok = trace("T", "a", "y")
        invalid = [None, (), {}, "A", False, [None], [1], [[]], [{}], [ok, deepcopy(ok)],
                   [ok, trace("T")], [dict(ok, extra=[])], [dict(ok, changed={})]]
        for key in ok:
            invalid.append([{k: v for k, v in ok.items() if k != key}])
        for key in ("reads", "changed"):
            invalid.extend([[{**ok, key: v}] for v in ("abc", (), None, True, 4)])
        for rows in invalid:
            with self.subTest(rows=rows):
                with self.assertRaises(ValueError):
                    suggest(rows)

    def test_wide_and_sparse(self):
        names = [f"r{i:05d}" for i in range(10000)]
        rows = [trace(0, names, "x"), trace(1, names[:5000] + names[5001:])]
        out = suggest(rows)
        self.assertEqual(len(out), len(names))
        self.assertEqual([r["resource"] for r in out if r["rise"]], [names[5000]])
        self.assertEqual(out[0]["twins"], 9998)
        singles = [trace(i, [name], [name]) for i, name in enumerate(names)]
        singles.append(trace("empty"))
        out = suggest(singles)
        self.assertTrue(all(r["rise"] == 1 and r["twins"] == 0 for r in out))

    def test_same_visible_history_cannot_prove_causation(self):
        # A delayed delivery from A is indistinguishable from an immediate B.
        delayed = [trace(0, "A"), trace(1, "B", "t"), trace(2, "C"),
                   trace(3, "D"), trace(4)]
        self.assertEqual([(r["resource"], r["rise"], r["mixed"]) for r in suggest(delayed)],
                         [("B", 1, 0)])


if __name__ == "__main__":
    unittest.main()
