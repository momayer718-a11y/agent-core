"""Contract tests for itemdiff."""

from copy import deepcopy
import unittest

from corework.itemdiff import changes


MAX = 2**63 - 1


class IntLike(int):
    pass


class StrLike(str):
    pass


class DictLike(dict):
    pass


class ListLike(list):
    pass


class ChangeTests(unittest.TestCase):
    def test_empty(self):
        self.assertEqual(changes({}, {}, {}), {"delta": {}, "sides": {}})

    def test_singleton_same_namespace_spelling(self):
        self.assertEqual(changes({"x": ["x", 0, 2, 0]}, {"x": 2}, {"x": 2}), {
            "delta": {"x": 0},
            "sides": {"x": {"saved": 0, "lost": 0, "slower": [], "faster": [], "first": None}}
        })

    def test_do_not_net(self):
        jobs = {"z": ["z", 0, 1, 5], "b": ["z", 0, 3, 0], "a": ["z", 7, 1, 50]}
        got = changes(jobs, {"b": 7, "a": 2, "z": 2}, {"a": 5, "z": 3, "b": 3})
        self.assertEqual(got, {"delta": {"a": 3, "b": -4, "z": 1},
                               "sides": {"z": {"saved": 4, "lost": 4, "slower": ["a", "z"],
                                               "faster": ["b"], "first": "z"}}})

    def test_tie_break_and_orders(self):
        jobs = {"z": ["9", 4, 1, 1], "3": ["A", 6, 1, 1], "10": ["z", 2, 1, 1],
                "b": ["9", 4, 1, 1], "a": ["9", 5, 1, 1], "2": ["A", 7, 1, 1]}
        base = {j: 3 for j in jobs}
        trial = {"3": 2, "10": 3, "b": 6, "z": 4, "2": 1, "a": 4}
        got = changes(jobs, base, trial)
        self.assertEqual(list(got["delta"]), ["10", "2", "3", "a", "b", "z"])
        self.assertEqual(list(got["sides"]), ["9", "A", "z"])
        self.assertEqual(got["sides"]["9"]["slower"], ["a", "b", "z"])
        self.assertEqual(got["sides"]["9"]["first"], "b")
        self.assertEqual(got["sides"]["A"]["faster"], ["2", "3"])
        self.assertIsNone(got["sides"]["A"]["first"])
        self.assertIsNone(got["sides"]["z"]["first"])

    def test_sums_above_limit(self):
        jobs = {j: ["Y", MAX, 1, MAX] for j in "abcd"}
        got = changes(jobs, dict(zip("abcd", [MAX, MAX, 1, 1])),
                      dict(zip("abcd", [1, 1, MAX, MAX])))
        self.assertEqual(got["sides"]["Y"]["saved"], 2 * (MAX-1))
        self.assertEqual(got["sides"]["Y"]["lost"], 2 * (MAX-1))
        self.assertEqual(got["delta"]["a"], 1-MAX)
        self.assertEqual(got["delta"]["d"], MAX-1)

    def test_boundary_and_punctuation(self):
        key, side = "0" + "-_." * 21, "a" * 64
        got = changes({key: [side, 0, MAX, MAX]}, {key: MAX}, {key: MAX})
        self.assertEqual(got["delta"], {key: 0})
        self.assertIn(side, got["sides"])

    def test_no_input_or_output_aliases(self):
        row = ["q", 2, 2, 4]
        jobs = {"w": row, "q": row, "x": ["e", 2, 2, 4]}
        durations = dict.fromkeys(jobs, 5)
        saved = deepcopy((jobs, durations))
        a = changes(jobs, durations, durations)
        b = changes(jobs, durations, durations)
        a["sides"]["q"]["slower"].append("x")
        a["delta"]["w"] = 7
        self.assertFalse(a["sides"]["e"]["slower"])
        self.assertFalse(a["sides"]["q"]["faster"])
        self.assertFalse(b["sides"]["q"]["slower"])
        self.assertEqual(b["delta"]["w"], 0)
        self.assertEqual(saved, (jobs, durations))

    def test_missing_and_extra(self):
        for bad in ({}, {"b": 3}, {"a": 3, "b": 3}):
            for i in (1, 2):
                args = [{"a": ["x", 2, 2, 2]}, {"a": 2}, {"a": 4}]
                args[i] = bad
                self.assertRaises(ValueError, changes, *args)
        self.assertRaises(ValueError, changes, {}, {"a": 2}, {"a": 2})

    def test_containers(self):
        for bad in (None, 2, "x", False, [], (), DictLike()):
            for i in range(3):
                args = [{}, {}, {}]
                args[i] = bad
                self.assertRaises(ValueError, changes, *args)

    def test_bad_rows(self):
        row = ["x", 0, 1, 2]
        for bad in (None, {}, 0, "x012", row[:3], row+[4], tuple(row), ListLike(row)):
            self.assertRaises(ValueError, changes, {"a": bad}, {"a": 1}, {"a": 2})

    def test_bad_ids(self):
        for key in ("", ".x", "_", "-1", "x\n", "a:b", "é", "２", "x\x00", "a" * 65,
                    "a b", True, 7, None, StrLike("a")):
            self.assertRaises(ValueError, changes, {key: ["a", 0, 1, 1]}, {key: 2}, {key: 2})
            self.assertRaises(ValueError, changes, {"a": [key, 0, 1, 1]}, {"a": 2}, {"a": 2})
        for i in (1, 2):
            args = [{"a": ["x", 0, 1, 1]}, {"a": 1}, {"a": 1}]
            args[i] = {StrLike("a"): 1}
            self.assertRaises(ValueError, changes, *args)

    def test_invalid_times(self):
        for value in (-1, MAX+1, 1.0, True, False, IntLike(2), "1", None, [], {}):
            for index in (1, 2, 3):
                row = ["x", 0, 1, 4]
                row[index] = value
                self.assertRaises(ValueError, changes, {"x": row}, {"x": 2}, {"x": 3})
            for i in (1, 2):
                args = [{"x": ["x", 0, 1, 4]}, {"x": 3}, {"x": 4}]
                args[i] = {"x": value}
                self.assertRaises(ValueError, changes, *args)

    def test_service_bounds_both_arms(self):
        self.assertRaises(ValueError, changes, {"x": ["q", 2, 0, 0]}, {"x": 1}, {"x": 2})
        for left, right in ((2, 3), (3, 2), (0, 0)):
            self.assertRaises(ValueError, changes, {"j": ["j", 0, 3, 1]},
                              {"j": left}, {"j": right})

    def test_late_malformed_row(self):
        jobs = {"a": ["a", 0, 1, 0], "z": ["a", 0, 3, 0]}
        self.assertRaises(ValueError, changes, jobs, {"a": 1, "z": 3}, {"a": 7, "z": 2})


if __name__ == "__main__":
    unittest.main()
