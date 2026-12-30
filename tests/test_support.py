"""Self-contained contract tests. Only the import below changes in a package."""

from copy import deepcopy
from itertools import permutations, product
import json
import unittest

from corework.support import support


class SupportTests(unittest.TestCase):
    def expect(self, options, possible):
        before = deepcopy(options)
        result = support(options)
        self.assertEqual(options, before)
        self.assertEqual(result, json.loads(json.dumps(result)))
        self.assertEqual(set(result), {"one", "possible", "shortage"})
        self.assertEqual(sorted(options), list(result["possible"]))
        if possible is None:
            self.assertIsNone(result["one"])
            self.assertEqual(result["possible"], {k: [] for k in options})
            group = result["shortage"]
            self.assertTrue(group)
            self.assertEqual(group, sorted(set(group)))
            self.assertTrue(set(group) <= options.keys())
            self.assertLess(len({v for k in group for v in options[k]}), len(group))
        else:
            self.assertEqual(result["shortage"], [])
            self.assertEqual(result["possible"], possible)
            one = result["one"]
            self.assertEqual(list(one), sorted(options))
            self.assertEqual(len(set(one.values())), len(options))
            self.assertTrue(all(r in possible[k] for k, r in one.items()))
        flipped = {k: values[::-1] for k, values in reversed(options.items())}
        self.assertEqual(support(flipped), result)
        return result

    def reject(self, value):
        old = deepcopy(value)
        with self.assertRaises(ValueError):
            support(value)
        self.assertEqual(old, value)

    def test_empty(self):
        self.assertEqual(self.expect({}, {}), {"one": {}, "possible": {}, "shortage": []})
        self.expect({"a": []}, None)

    def test_same_text_on_both_sides(self):
        self.expect({"a": ["a", "b"], "b": ["b"]}, {"a": ["a"], "b": ["b"]})

    def test_cycle_can_move_even_without_a_spare(self):
        choices = {"p": ["x", "z"], "q": ["x", "y"], "r": ["y", "z"]}
        self.expect(choices, choices)

    def test_long_exchange_to_unused_return(self):
        choices = {"p": ["u", "v"], "q": ["v", "w"], "r": ["w", "x"]}
        self.expect(choices, choices)

    def test_spare_on_wrong_side_does_not_help(self):
        self.expect({"a": ["u", "v", "w"], "b": ["v"]}, {"a": ["u", "w"], "b": ["v"]})

    def test_bottleneck_without_a_singleton(self):
        self.expect({"a": ["p", "q"], "b": ["p", "q"], "c": ["p", "q", "s"], "d": ["s", "t"]},
                    {"a": ["p", "q"], "b": ["p", "q"], "c": ["s"], "d": ["t"]})

    def test_local_shortage_despite_enough_global_returns(self):
        result = self.expect({"k": ["a", "b"], "p": ["a", "b"], "q": ["a", "b"],
                              "s": ["b", "c", "d", "e"]}, None)
        self.assertEqual(result["shortage"], ["k", "p", "q"])

    def test_partial_matches_never_leak(self):
        self.expect({"a": [], "b": ["c"], "d": ["d", "z"]}, None)
        self.expect({"u": ["x"], "v": ["x"], "w": ["y"], "z": ["y"]}, None)

    def test_possible_does_not_mean_jointly_possible(self):
        choices = {"a": ["x", "y"], "b": ["x", "y"]}
        self.expect(choices, choices)
        self.expect({"a": ["x"], "b": ["x"]}, None)

    def test_result_is_independent(self):
        row = ["r1", "r2"]
        options = {"a": row, "b": row}
        result = self.expect(options, options)
        result["one"].clear()
        result["possible"]["a"].clear()
        self.assertEqual(row, ["r1", "r2"])
        self.assertEqual(result["possible"]["b"], row)
        self.expect(options, options)
        failure = self.expect({"a": [], "b": []}, None)
        failure["possible"]["a"].append("x")
        self.assertEqual(failure["possible"]["b"], [])

    def test_deterministic_choice_for_every_order(self):
        keys = ["b", "0", "A"]
        values = ["r2", "r1", "r0"]
        rows = list(permutations(values))
        reference = support({k: values for k in keys})
        for order in permutations(keys):
            for a, b in product(rows, repeat=2):
                case = {k: list(row) for k, row in zip(order, [a, b, a])}
                self.assertEqual(support(case), reference)

    def test_id_boundaries_and_order(self):
        long_id = "a" + "._-" * 21
        valid = {"z": [long_id, "a", "Z", "0"], long_id: ["b"]}
        self.expect(valid, {"z": ["0", "Z", "a", long_id], long_id: ["b"]})

    def test_reject_bad_ids(self):
        for key in ("", "z" * 65, ".", "-A", "_3", "a ", "a\n", "a\r", "a/b", "a\x00",
                    "全", "a４", "aé", "A!", "x:y", None, 1.0, 1, True, False, ("r",)):
            with self.subTest(key=key):
                self.reject({key: ["v"]})
                self.reject({"key": [key]})
        for item in ([], {}, ["x"], {"k": True}):
            self.reject({"key": [item]})

    def test_reject_bad_containers(self):
        for item in ([], [[]], None, "ab", 0, 1, False, 1.5, ("x",)):
            self.reject(item)
        for row in (None, 1, False, 2.5, "ab", ("x",), {"returns": ["a"]}, {}):
            self.reject({"k": row})

    def test_reject_bad_candidates_even_after_shortage(self):
        self.reject({"q": ["x", "y", "x"]})
        self.reject({"p": [], "q": ["x", "x"]})
        self.reject({"x": ["a"], "y": ["a"], "z": ["invalid "]})

    def test_deep_augmentation_and_component(self):
        keys = [f"e{i:05}" for i in range(6000)]
        chain = {a: [a, b] for a, b in zip(keys, keys[1:])}
        chain[keys[-1]] = [keys[0]]
        result = support(chain)
        expected = dict(zip(keys, keys[1:] + keys[:1]))
        self.assertEqual(result["one"], expected)
        self.assertEqual(result["possible"], {k: [v] for k, v in expected.items()})
        chain[keys[-1]] = [keys[0], keys[-1]]
        self.assertEqual(support(chain)["possible"], chain)


if __name__ == "__main__":
    unittest.main()
