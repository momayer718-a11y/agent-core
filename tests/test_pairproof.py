"""Only the pairproof import needs adjustment for package integration."""

from copy import deepcopy
import json
import unittest

from corework.pairproof import witness


class PairProofTests(unittest.TestCase):
    def valid(self, options, focus, allowed):
        actual = witness(options, focus, allowed)
        self.assertIs(type(actual), dict)
        self.assertEqual(list(actual), sorted(options))
        self.assertEqual(len(set(actual.values())), len(options))
        self.assertIn(actual[focus], allowed)
        for take in options:
            self.assertIn(actual[take], options[take])
        return actual

    def test_opposite_full_explanations(self):
        graph = {"t1": ["x", "z"], "t2": ["x", "y"], "t3": ["y", "z"]}
        self.assertEqual(witness(graph, "t1", ["x"]), {"t1": "x", "t2": "y", "t3": "z"})
        self.assertEqual(witness(graph, "t1", ["z"]), {"t1": "z", "t2": "x", "t3": "y"})

    def test_compatible_edge_can_be_globally_impossible(self):
        graph = {"t1": ["x", "z"], "t2": ["x", "y"], "t3": ["x", "y"]}
        self.assertIsNone(witness(graph, "t1", ["x"]))
        self.assertEqual(self.valid(graph, "t1", ["x", "z"])["t1"], "z")

    def test_shortage_outside_focus(self):
        graph = {"t": ["a", "b", "c"], "u": ["z"], "v": ["z"]}
        self.assertIsNone(witness(graph, "t", ["b"]))

    def test_empty_choices(self):
        self.assertIsNone(witness({"t": ["r"]}, "t", []))
        self.assertIsNone(witness({"t": []}, "t", []))
        self.assertIsNone(witness({"t": ["r"], "other": []}, "t", ["r"]))

    def test_distinct_namespaces_and_extra_returns(self):
        graph = {"A": ["A", "B", "C"], "B": ["A", "B", "D"]}
        self.assertEqual(self.valid(graph, "A", ["A"])["A"], "A")
        self.assertIn(self.valid(graph, "A", ["B"])["B"], {"A", "D"})

    def test_determinism_and_no_aliasing(self):
        same = ["c", "a", "b", "x"]
        graph = {"z": same, "Z": same, "0": same}
        saved = deepcopy(graph)
        actual = self.valid(graph, "z", same)
        self.assertEqual(graph, saved)
        reversed_graph = {u: graph[u][::-1] for u in reversed(graph)}
        second = self.valid(reversed_graph, "z", same[::-1])
        self.assertEqual(json.dumps(actual), json.dumps(second))
        actual.clear()
        self.assertEqual(witness(graph, "z", same), second)
        self.assertEqual(graph, saved)

    def test_boundaries(self):
        long_name = "9" + ".-_" * 21
        self.assertEqual(witness({long_name: [long_name]}, long_name, [long_name]),
                         {long_name: long_name})
        self.valid({"0": ["Z", "z"], "a": ["z", "Z"]}, "0", ["Z", "z"])

    def test_invalid_ids_in_all_positions(self):
        for bad in (None, True, 3, 2.5, b"a", "", "a"*65, "a\n", " x", "_x", "-a",
                    ".b", "x!", "x/y", "Ｘ", "ñ", "a\0"):
            with self.subTest(bad=bad):
                self.assertRaises(ValueError, witness, {"a": ["x"], bad: ["y"]}, "a", ["x"])
                self.assertRaises(ValueError, witness, {"a": [bad]}, "a", [])
                self.assertRaises(ValueError, witness, {"a": ["x"]}, bad, [])
                self.assertRaises(ValueError, witness, {"a": ["x"]}, "a", [bad])

    def test_reject_non_json_shapes(self):
        for bad in (None, False, 0, "x", ("x",), {"x"}, object()):
            self.assertRaises(ValueError, witness, bad, "x", [])
            self.assertRaises(ValueError, witness, {"x": bad}, "x", [])
            self.assertRaises(ValueError, witness, {"x": ["x"]}, "x", bad)
        self.assertRaises(ValueError, witness, [], "x", [])
        for bad in ({}, []):
            self.assertRaises(ValueError, witness, {"x": [bad]}, "x", [])
            self.assertRaises(ValueError, witness, {"x": ["x"]}, bad, [])
            self.assertRaises(ValueError, witness, {"x": ["x"]}, "x", [bad])

    def test_unknown_focus_or_non_subset(self):
        self.assertRaises(ValueError, witness, {}, "x", [])
        self.assertRaises(ValueError, witness, {"t": ["r"]}, "r", ["r"])
        self.assertRaises(ValueError, witness, {"t": ["r"], "s": ["z"]}, "t", ["r", "z"])
        self.assertRaises(ValueError, witness, {"t": []}, "t", ["r"])

    def test_duplicates_rejected(self):
        self.assertRaises(ValueError, witness, {"t": ["r", "r"]}, "t", ["r"])
        self.assertRaises(ValueError, witness, {"t": ["r"]}, "t", ["r", "r"])

    def test_invalid_even_when_infeasible(self):
        for bad in (["x", "x"], [[]], [None], {"a": 1}, ()):
            options = {"a": [], "b": ["y"], "z": bad}
            old = deepcopy(options)
            self.assertRaises(ValueError, witness, options, "a", [])
            self.assertEqual(options, old)

    def test_long_augmenting_path(self):
        size = 6000
        labels = [f"n{i:05d}" for i in range(size)]
        graph = {name: labels[i:i+2] for i, name in enumerate(labels[:-1])}
        graph[labels[-1]] = [labels[0]]
        result = self.valid(graph, labels[-1], [labels[0]])
        self.assertEqual(list(result.values()), labels[1:] + labels[:1])
        self.assertIsNone(witness(graph, labels[0], [labels[0]]))


if __name__ == "__main__":
    unittest.main()
