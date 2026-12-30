"""Contract tests for physical local prefixes. All jobs are synthetic."""

from copy import deepcopy
import unittest

from corework.localpast import prefixes


TOP = (1 << 63) - 1


class Integer(int):
    pass


class Text(str):
    pass


class List(list):
    pass


class Mapping(dict):
    pass


class LocalTests(unittest.TestCase):
    def setUp(self):
        self.jobs = {"z": ["b", 2, 1, 0], "a": ["b", 2, 2, 2],
                     "Old": ["b", 0, 1, 5], "0": ["0", 0, 1, 5]}
        self.times = {"Old": [0, 1, 2], "a": [2, 2, 4], "0": [0, 0, 1], "z": [4, 5, 6]}

    def test_empty(self):
        self.assertEqual(prefixes({}, {}), {})

    def test_arrivals_and_returns_include_the_decision_tick(self):
        result = prefixes(self.jobs, self.times)
        self.assertEqual(list(result), ["0", "Old", "a", "z"])
        self.assertEqual(result["Old"], {"arrived": ["Old"], "returned": []})
        self.assertEqual(result["0"], {"arrived": ["0"], "returned": []})
        self.assertEqual(result["a"], {"arrived": ["Old", "a", "z"], "returned": ["Old"]})
        self.assertEqual(result["z"], result["a"])

    def test_arrival_not_submission_and_no_other_side(self):
        jobs = {"Z": ["z", 0, 1, 0], "y": ["Y", 1, 1, 0],
                "X": ["z", 3, 1, 8], "x": ["z", 4, 1, 0]}
        times = {"Z": [4, 6, 7], "y": [1, 1, 2], "X": [3, 3, 4], "x": [4, 4, 5]}
        result = prefixes(jobs, times)
        self.assertEqual(result["Z"], {"arrived": ["Z"], "returned": []})
        self.assertEqual(result["X"], {"arrived": ["Z", "X"], "returned": []})
        self.assertEqual(result["x"], {"arrived": ["Z", "X", "x"], "returned": ["X"]})

    def test_return_order_can_differ_from_arrival_order(self):
        jobs = {k: ["t", t, 1, 0] for k, t in zip("rzAaP", (0, 1, 2, 2, 9))}
        finish = {"r": 7, "z": 5, "A": 5, "a": 4, "P": 10}
        times = {k: [v - 1, v - 1, v] for k, v in finish.items()}
        result = prefixes(jobs, times)
        self.assertEqual(result["P"]["arrived"], ["r", "z", "A", "a", "P"])
        self.assertEqual(result["P"]["returned"], ["a", "A", "z", "r"])

    def test_many_sides_without_time_stepping(self):
        keys = [f"x{i}" for i in range(12000)]
        jobs = {k: [k, TOP - 1, 1, TOP] for k in reversed(keys)}
        times = {k: [TOP - 1, TOP - 1, TOP] for k in keys}
        result = prefixes(jobs, times)
        self.assertEqual(list(result), sorted(keys))
        self.assertTrue(all(v == {"arrived": [k], "returned": []} for k, v in result.items()))

    def test_limits_and_separate_namespaces(self):
        long = "7.-_" + "a" * 60
        jobs = {long: [long, 0, TOP, TOP], "0": [long, TOP - 1, 1, 0]}
        times = {long: [0, 0, TOP], "0": [TOP - 1, TOP - 1, TOP]}
        self.assertEqual(prefixes(jobs, times)["0"], {"arrived": [long, "0"], "returned": []})

    def test_no_shared_lists_or_input_changes(self):
        past = deepcopy((self.jobs, self.times))
        a = prefixes(self.jobs, self.times)
        a["a"]["arrived"].clear()
        a["a"]["returned"].clear()
        self.assertEqual(a["z"], {"arrived": ["Old", "a", "z"], "returned": ["Old"]})
        self.assertEqual(prefixes(self.jobs, self.times)["a"], a["z"])
        self.assertEqual((self.jobs, self.times), past)

    def test_permuted_inputs_and_future_changes(self):
        wanted = prefixes(self.jobs, self.times)
        result = prefixes(dict(reversed(tuple(self.jobs.items()))),
                          dict(reversed(tuple(self.times.items()))))
        self.assertEqual(list(result.items()), list(wanted.items()))
        later = self.jobs | {"n": ["b", 3, 1, 0]}
        times = self.times | {"z": [2, 10, 11], "n": [3, 3, 4]}
        self.assertEqual(prefixes(later, times)["z"], wanted["z"])

    def test_two_dictionaries_only(self):
        for bad in [None, False, 0, [], (), "", Mapping()]:
            with self.assertRaises(ValueError):
                prefixes(bad, {})
            with self.assertRaises(ValueError):
                prefixes({}, bad)

    def test_matching_keys_required(self):
        for times in ({}, self.times | {"more": [1, 2, 3]},
                      {("other" if k == "z" else k): v for k, v in self.times.items()}):
            with self.assertRaises(ValueError):
                prefixes(self.jobs, times)

    def test_identifiers(self):
        for key in (None, 1, False, "", "_a", "-a", ".a", "A B", "x\n", "a\x00",
                    "Z" * 65, "é", "Ａ", "a:b", Text("j")):
            with self.assertRaises(ValueError):
                prefixes({key: ["s", 0, 1, 1]}, {"j": [0, 0, 1]})
            with self.assertRaises(ValueError):
                prefixes({"j": ["s", 0, 1, 1]}, {key: [0, 0, 1]})
            with self.assertRaises(ValueError):
                prefixes({"j": [key, 0, 1, 1]}, {"j": [0, 0, 1]})
        for bad in ([], {}):
            with self.assertRaises(ValueError):
                prefixes({"j": [bad, 0, 1, 0]}, {"j": [0, 0, 1]})

    def test_exact_row_shapes(self):
        job, time = ["s", 0, 1, 1], [0, 0, 1]
        for valid, left in ((job, True), (time, False)):
            for bad in (None, {}, True, False, 0, "1234", tuple(valid), List(valid),
                        valid[:-1], valid + [0], []):
                with self.assertRaises(ValueError):
                    prefixes({"j": bad if left else job}, {"j": time if left else bad})

    def test_time_fields_strict_and_bounded(self):
        for row, indices in ((0, (1, 2, 3)), (1, (0, 1, 2))):
            for field in indices:
                for bad in (False, True, None, 1.0, "1", -1, TOP + 1, [], {}, Integer(1)):
                    values = [["s", 1, 1, 1], [1, 1, 2]]
                    if field == 2 and row == 1 and isinstance(bad, Integer):
                        bad = Integer(2)
                    values[row][field] = bad
                    with self.assertRaises(ValueError):
                        prefixes({"j": values[0]}, {"j": values[1]})

    def test_temporal_inconsistencies(self):
        for time in ([1, 2, 4], [3, 2, 4], [2, 2, 2], [2, 2, 1],
                     [2, 2, 3], [2, 3, 7], [TOP, TOP, TOP]):
            with self.assertRaises(ValueError):
                prefixes({"j": ["s", 2, 2, 0]}, {"j": time})
        with self.assertRaises(ValueError):
            prefixes({"j": ["s", 0, 0, 1]}, {"j": [0, 0, 0]})

    def test_bad_last_row_does_not_mutate_or_escape_checks(self):
        wrong = self.times | {"n": [100, 100, 102]}
        args = self.jobs | {"n": ["p", 100, 1, 100]}, wrong
        saved = deepcopy(args)
        with self.assertRaises(ValueError):
            prefixes(*args)
        self.assertEqual(args, saved)


if __name__ == "__main__":
    unittest.main()
