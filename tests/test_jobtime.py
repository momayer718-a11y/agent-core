"""Contract tests for complete job histories."""

from copy import deepcopy
import json
import unittest

from corework.jobtime import measure


MAX = 2**63 - 1


class Number(int):
    pass


class Name(str):
    pass


class Mapping(dict):
    pass


class Row(list):
    pass


class JobTimeTests(unittest.TestCase):
    def test_empty(self):
        self.assertEqual(measure({}, {}), {"by_job": {}, "by_side": {}, "end": None})

    def test_decomposition_and_totals(self):
        jobs = {"z": ["A", 8, 1, 0], "p": ["B", 3, 4, 8], "a": ["B", 0, 2, 4]}
        times = {"p": [5, 7, 11], "z": [8, 8, 9], "a": [1, 3, 5]}
        result = measure(jobs, times)
        self.assertEqual(result, {
            "by_job": {
                "a": {"outside": 1, "queue": 2, "service": 2, "total": 5, "late": True},
                "p": {"outside": 2, "queue": 2, "service": 4, "total": 8, "late": False},
                "z": {"outside": 0, "queue": 0, "service": 1, "total": 1, "late": True},
            },
            "by_side": {"A": {"total": 1, "worst": 1, "late": 1},
                        "B": {"total": 13, "worst": 8, "late": 1}},
            "end": 11,
        })
        self.assertIs(result["by_job"]["p"]["late"], False)
        self.assertIs(result["by_job"]["z"]["late"], True)
        self.assertIs(type(result["by_side"]["A"]["late"]), int)

    def test_moving_waiting_outside_cannot_save_time(self):
        jobs = {"same": ["same", 1, 2, 4]}
        a = measure(jobs, {"same": [1, 4, 6]})
        b = measure(jobs, {"same": [4, 4, 6]})
        self.assertEqual(a["by_side"], b["by_side"])
        self.assertEqual(b["by_job"]["same"]["outside"], 3)
        self.assertEqual(b["by_job"]["same"]["queue"], 0)
        self.assertTrue(b["by_job"]["same"]["late"])

    def test_coincident_intervals_and_endpoints(self):
        data = measure({"a": ["x", 2, 2, 2], "b": ["y", 2, 2, 1], "c": ["z", 4, 1, 1]},
                       {"c": [4, 4, 5], "a": [2, 2, 4], "b": [2, 2, 4]})
        self.assertEqual([v["late"] for v in data["by_side"].values()], [0, 1, 0])
        self.assertEqual(data["end"], 5)

    def test_aggregate_can_exceed_tick_bound(self):
        data = measure({"A": ["q", 0, MAX, MAX], "B": ["q", 0, 1, 0]},
                       {"A": [0, 0, MAX], "B": [MAX-1, MAX-1, MAX]})
        self.assertEqual(data["by_side"]["q"], {"total": 2*MAX, "worst": MAX, "late": 1})
        self.assertEqual(data["end"], MAX)

    def test_lexical_order_and_no_aliases(self):
        names = ["Z", "b2", "b10", "B", "a-", "a_", "a.", "1" + "-._"*21]
        a = {n: [k, 0, 1, 1] for n, k in zip(names, reversed(names))}
        b = dict.fromkeys(names, [0, 0, 1])
        original = deepcopy((a, b))
        result = measure(a, b)
        self.assertEqual(list(result["by_job"]), sorted(names))
        self.assertEqual(list(result["by_side"]), sorted(names))
        self.assertEqual(json.dumps(result), json.dumps(measure(dict(reversed(list(a.items()))),
                                                              dict(reversed(list(b.items()))))))
        result["by_job"]["Z"]["total"] = 10
        result["by_side"]["B"]["late"] = 9
        self.assertEqual(result["by_job"]["B"]["total"], 1)
        self.assertEqual(result["by_side"]["Z"]["late"], 0)
        self.assertEqual((a, b), original)
        self.assertEqual(measure(a, b)["by_side"]["B"]["late"], 0)

    def test_top_level_types(self):
        for invalid in (None, 0, True, [], (), "a", Mapping()):
            with self.subTest(invalid=invalid):
                with self.assertRaises(ValueError):
                    measure(invalid, {})
                with self.assertRaises(ValueError):
                    measure({}, invalid)

    def test_incomplete_extra_or_replaced_job(self):
        jobs = {"a": ["x", 0, 1, 1], "slow": ["x", 1, 1, 1]}
        for bad in ({}, {"a": [0, 0, 1]}, {"a": [0, 0, 1], "b": [1, 1, 2]},
                    {"a": [0, 0, 1], "slow": [1, 1, 2], "copy": [1, 1, 2]}):
            with self.assertRaises(ValueError):
                measure(jobs, bad)
        with self.assertRaises(ValueError):
            measure({}, {"a": [0, 0, 1]})

    def test_bad_ids_in_all_three_positions(self):
        for bad in ("", ".", " a", "_a", "a\n", "A/b", "x\x00", "Ａ", "Z２", "a"*65, Name("a"),
                    0, True, None, ("a",)):
            with self.subTest(bad=bad):
                with self.assertRaises(ValueError):
                    measure({bad: ["x", 0, 1, 1]}, {bad: [0, 0, 1]})
                with self.assertRaises(ValueError):
                    measure({"a": [bad, 0, 1, 1]}, {"a": [0, 0, 1]})
        with self.assertRaises(ValueError):
            measure({"a": ["x", 0, 1, 1]}, {Name("a"): [0, 0, 1]})

    def test_wrong_rows_and_extra_fields(self):
        for bad in (None, (), {}, True, "abcd", [], ["x", 0, 1], ["x", 0, 1, 3, 5],
                    ("x", 0, 1, 2), Row(["x", 0, 1, 1])):
            with self.assertRaises(ValueError):
                measure({"a": bad}, {"a": [0, 0, 1]})
        for bad in (None, [], "123", {}, [0, 1], [0, 1, 2, 3], (0, 0, 1), Row([0, 0, 1])):
            with self.assertRaises(ValueError):
                measure({"a": ["x", 0, 1, 1]}, {"a": bad})

    def test_each_numeric_field_is_strict(self):
        for bad in (False, True, None, 0.0, 1.0, "0", {}, [], -1, MAX+1, 10**100, Number(0), Number(1)):
            for slot in range(6):
                values = [0, 1, 1, 0, 0, 1]
                values[slot] = bad
                with self.subTest(bad=bad, slot=slot), self.assertRaises(ValueError):
                    measure({"a": ["x", *values[:3]]}, {"a": values[3:]})

    def test_negative_intervals_or_changed_work(self):
        for need, times in [(1, [1, 3, 4]), (1, [3, 2, 3]), (0, [2, 2, 2]),
                            (1, [2, 3, 2]), (2, [2, 2, 3]), (1, [2, 3, 5]), (0, [2, 2, 3])]:
            with self.subTest(need=need, times=times), self.assertRaises(ValueError):
                measure({"a": ["x", 2, need, 1]}, {"a": times})

    def test_many_jobs_and_sides(self):
        jobs = {str(i): [str(i % 500), i, 3, 3] for i in range(12000)}
        times = {k: [v[1], v[1], v[1]+3] for k, v in jobs.items()}
        result = measure(jobs, times)
        self.assertEqual(len(result["by_job"]), 12000)
        self.assertEqual(len(result["by_side"]), 500)
        self.assertEqual(result["by_side"]["3"]["total"], 72)


if __name__ == "__main__":
    unittest.main()
