"""Run with python3 -B -m unittest test_cadence."""

from copy import deepcopy
import json
import unittest

from corework.cadence import overdue


class CadenceTests(unittest.TestCase):
    def test_three_states_and_sorting(self):
        ref = {"b": 3, "A": 2, "B": 1, "z": 9, "a": 10, "a2": 1}
        live = {"z": [], "A": [0, 5], "b": [2, 7], "a2": [1, 9], "B": [1, 7]}
        self.assertEqual(overdue(ref, live, 10), {"late": ["A", "B"], "unknown": ["a", "z"]})

    def test_equality_is_not_late(self):
        for limit in (1, 2, 99, 10**100):
            ref = {"x": limit}
            self.assertEqual(overdue(ref, {"x": [0]}, limit), {"late": [], "unknown": []})
            self.assertEqual(overdue(ref, {"x": [0]}, limit + 1), {"late": ["x"], "unknown": []})

    def test_missing_and_empty_are_unknown_even_after_a_long_time(self):
        for cutoff in (0, 1, 20, 10**80):
            self.assertEqual(overdue({"b": 3, "a": 1}, {"b": []}, cutoff),
                             {"late": [], "unknown": ["a", "b"]})

    def test_only_the_last_observation_sets_the_gap(self):
        ref = {"A": 1, "B": 1}
        result = overdue(ref, {"A": [0, 1000], "B": [0, 999]}, 1001)
        self.assertEqual(result, {"late": ["B"], "unknown": []})

    def test_shared_ticks_and_lexical_ids(self):
        names = ["r2", "r10", "A_", "A-", "A.", "A", "9" + ".-_" * 21]
        history = [0, 3]
        self.assertEqual(overdue(dict.fromkeys(names, 2), dict.fromkeys(names, history), 6),
                         {"late": sorted(names), "unknown": []})

    def test_invalid_shapes(self):
        for bad in (None, [], (), "", False, 1, 0.0):
            with self.subTest(bad=bad):
                with self.assertRaises(ValueError):
                    overdue(bad, {}, 1)
                with self.assertRaises(ValueError):
                    overdue({"X": 1}, bad, 1)
        with self.assertRaises(ValueError):
            overdue({}, {}, 0)
        with self.assertRaises(ValueError):
            overdue({"x": 1}, {"X": []}, 2)

    def test_cutoff_and_limit_types(self):
        for v in (False, True, None, "1", 1.0, -1, [], {}):
            with self.subTest(value=v):
                with self.assertRaises(ValueError):
                    overdue({"X": 1}, {}, v)
                with self.assertRaises(ValueError):
                    overdue({"X": v}, {}, 9)
        with self.assertRaises(ValueError):
            overdue({"X": 0}, {}, 9)

    def test_invalid_source_anywhere(self):
        for v in ("", "X\n", "_1", ".1", "-A", "x.y ", "y\x00z", "a/b", "a:b", "Ａ", "x３",
                  "x" * 65, True, None, 5, 1.5):
            with self.subTest(value=v):
                with self.assertRaises(ValueError):
                    overdue({"ok": 1, v: 1}, {"ok": [1]}, 2)
                with self.assertRaises(ValueError):
                    overdue({"ok": 1}, {v: []}, 3)

    def test_bad_histories_and_cutoff_leakage(self):
        for v in (None, True, "5", 1, (), (1, 2), {}, [True], [False], [0, 1.0], [None],
                  ["3"], [{}], [[]], [-1, 0], [2, 2], [0, 2, 1, 3], [0, 5], [6], [10**100]):
            with self.subTest(history=v), self.assertRaises(ValueError):
                overdue({"x": 1, "y": 1}, {"x": [0], "y": v}, 5)
        with self.assertRaises(ValueError):
            overdue({"X": 1}, {"X": [0]}, 0)

    def test_inputs_results_and_reordering(self):
        ref = {"x": 3, "Y": 1, "Z": 2}
        live = {"Y": [1, 5], "x": [0]}
        before = deepcopy((ref, live))
        baseline = overdue(ref, live, 7)
        self.assertEqual((ref, live), before)
        self.assertEqual(json.loads(json.dumps(baseline)), baseline)
        self.assertEqual(overdue(dict(reversed(list(ref.items()))),
                                 dict(reversed(list(live.items()))), 7), baseline)
        baseline["late"].clear()
        self.assertEqual(overdue(ref, live, 7), {"late": ["Y", "x"], "unknown": ["Z"]})
        self.assertEqual((ref, live), before)

    def test_long_and_sparse(self):
        large = 10**90
        live = {"first": list(range(100000)), "last": [1, large - 1]}
        self.assertEqual(overdue({"last": 1, "first": 1}, live, large),
                         {"late": ["first"], "unknown": []})

    def test_silence_can_end_without_permanent_state(self):
        ref = {"a": 2}
        history = {"a": [2]}
        self.assertEqual(overdue(ref, history, 5)["late"], ["a"])
        history["a"].append(5)
        self.assertEqual(overdue(ref, history, 6), {"late": [], "unknown": []})


if __name__ == "__main__":
    unittest.main()
