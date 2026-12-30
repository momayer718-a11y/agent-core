"""Time-window contracts. All identifiers and records are synthetic."""

from copy import deepcopy
import unittest

from corework.travel import links


MAX = 2**63 - 1


class TravelTests(unittest.TestCase):
    def setUp(self):
        self.takes = {"b": 3, "a": 2}
        self.releases = {"R1": ["slow", 5], "R0": ["now", 2]}
        self.windows = {"slow": [2, 3], "now": [0, 0]}

    def test_both_endpoints_and_disjoint_sources(self):
        self.assertEqual(links(self.takes, self.releases, self.windows),
                         {"a": ["R0", "R1"], "b": ["R1"]})
        extra = {"below": ["slow", 3], "above": ["slow", 7], "other": ["now", 4]}
        self.assertEqual(links(self.takes, self.releases | extra, self.windows),
                         {"a": ["R0", "R1"], "b": ["R1"]})

    def test_zero_and_collisions_preserve_all_edges(self):
        takes = {"t2": 0, "t1": 0}
        releases = {"R": ["x", 0], "0": ["x", 0], "r": ["z", 0]}
        ans = links(takes, releases, {"x": [0, MAX], "z": [0, 0]})
        self.assertEqual(ans, {"t1": ["0", "R", "r"], "t2": ["0", "R", "r"]})
        self.assertIsNot(ans["t1"], ans["t2"])

    def test_shared_candidate_is_not_allocated(self):
        options = links({"a": 3, "b": 4}, {"r": ["s", 4]}, {"s": [0, 1]})
        self.assertEqual(options, {"a": ["r"], "b": ["r"]})

    def test_empty_inputs_and_no_match(self):
        self.assertEqual(links({}, {}, self.windows), {})
        self.assertEqual(links({}, self.releases, self.windows), {})
        self.assertEqual(links(self.takes, {}, self.windows), {"a": [], "b": []})
        self.assertEqual(links({"a": 6}, self.releases, self.windows), {"a": []})

    def test_names_not_times_control_order(self):
        takes = {"z": 0, "A": 2, "3": 1}
        releases = {"z1": ["S", 2], "a1": ["S", 5], "a11": ["S", 4], "a2": ["S", 3]}
        result = links(takes, releases, {"S": [0, 5]})
        self.assertEqual(list(result), ["3", "A", "z"])
        for names in result.values():
            self.assertEqual(names, ["a1", "a11", "a2", "z1"])

    def test_dictionary_order_and_purity(self):
        args = self.takes, self.releases, self.windows
        before = deepcopy(args)
        reversed_args = [dict(reversed(tuple(x.items()))) for x in args]
        ans = links(*args)
        self.assertEqual(list(ans.items()), list(links(*reversed_args).items()))
        ans["a"].clear()
        self.assertEqual(links(*args)["a"], ["R0", "R1"])
        self.assertEqual(args, before)

    def test_source_is_a_separate_namespace(self):
        name = "0.-_" + "a" * 60
        self.assertEqual(links({name: 2}, {"x": [name, 3], "y": ["x", 2]},
                               {name: [1, 1], "x": [0, 0]}), {name: ["x", "y"]})

    def test_exact_time_domain_limits(self):
        self.assertEqual(links({"a": MAX}, {"b": ["S", MAX]}, {"S": [0, 0]}),
                         {"a": ["b"]})
        self.assertEqual(links({"a": 0}, {"b": ["S", MAX]}, {"S": [MAX, MAX]}),
                         {"a": ["b"]})
        self.assertEqual(links({"a": MAX - 3}, {"b": ["S", MAX]}, {"S": [1, 3]}),
                         {"a": ["b"]})

    def test_overflow_checks_unobserved_sources(self):
        with self.assertRaises(ValueError):
            links({"a": 1}, {}, {"s": [0, MAX]})
        with self.assertRaises(ValueError):
            links({"a": MAX}, {"b": ["s", MAX]}, {"s": [0, 0], "unused": [0, 1]})

    def test_bad_outer_type_and_empty_windows(self):
        for wrong in (None, [], (), "", 0, True, [["key", 0]]):
            for index in range(3):
                args = [self.takes, self.releases, self.windows]
                args[index] = wrong
                with self.assertRaises(ValueError):
                    links(*args)
        with self.assertRaises(ValueError):
            links({}, {}, {})

    def test_invalid_names_in_every_position(self):
        for bad in (0, None, False, "", "-a", "_a", ".a", "Ａ", "é", "0/1", "a:b",
                    "a b", "a\n", "a\x00", "x" * 65):
            for args in (({bad: 0}, {}, self.windows),
                         ({}, {bad: ["now", 0]}, self.windows),
                         ({}, {"R": [bad, 0]}, self.windows),
                         ({}, {}, {bad: [0, 0]})):
                with self.subTest(bad=bad), self.assertRaises(ValueError):
                    links(*args)
        for source in ([], {}):
            with self.assertRaises(ValueError):
                links({}, {"x": [source, 0]}, self.windows)

    def test_only_bounded_plain_integers(self):
        for value in (-1, MAX + 1, True, False, 1.0, "1", None, {}, []):
            for args in (({"t": value}, {}, {"S": [0, 0]}),
                         ({}, {"r": ["now", value]}, self.windows),
                         ({}, {}, {"S": [0, value]}),
                         ({}, {}, {"S": [value, MAX]})):
                with self.subTest(bad=value), self.assertRaises(ValueError):
                    links(*args)

    def test_invalid_tuple_shapes_and_extra_fields(self):
        for wrong in ([], [0], [0, 0, 1], (0, 1), {}, "09", None, True, 0):
            with self.assertRaises(ValueError):
                links({}, {}, {"x": wrong})
        for wrong in ([], ["now"], ["now", 0, 1], ("now", 0), {}, "S0", None, True, 0):
            with self.assertRaises(ValueError):
                links({}, {"r": wrong}, self.windows)

    def test_bad_source_inverted_window_and_overlap(self):
        with self.assertRaises(ValueError):
            links({}, {"r": ["absent", 3]}, self.windows)
        with self.assertRaises(ValueError):
            links({}, {}, self.windows | {"unused": [1, 0]})
        with self.assertRaises(ValueError):
            links({"R1": 50}, self.releases, self.windows)

    def test_failure_does_not_mutate_inputs(self):
        bad = (self.takes, self.releases | {"r": ["slow", False]}, self.windows)
        old = deepcopy(bad)
        with self.assertRaises(ValueError):
            links(*bad)
        self.assertEqual(bad, old)

    def test_sparse_times_and_many_sources(self):
        size = 12000
        events = {f"t{i}": i * 100000000 for i in reversed(range(size))}
        returned = {f"r{i}": [f"s{i}", events[f"t{i}"] + i] for i in range(size)}
        windows = {f"s{i}": [i, i] for i in range(size)}
        result = links(events, returned, windows)
        self.assertEqual(len(result), size)
        self.assertTrue(all(result[f"t{i}"] == [f"r{i}"] for i in range(size)))


if __name__ == "__main__":
    unittest.main()
