"""Portable exposure contract checks."""

from copy import deepcopy
import json
import unittest

from corework.exposure import affected


class ExposureTests(unittest.TestCase):
    def expect(self, ways, suspect, expected):
        before = deepcopy((ways, suspect))
        result = affected(ways, suspect)
        self.assertEqual(result, expected)
        self.assertEqual((ways, suspect), before)
        self.assertEqual(json.loads(json.dumps(result)), expected)

    def reject(self, ways, suspect):
        before = deepcopy((ways, suspect))
        with self.assertRaises(ValueError):
            affected(ways, suspect)
        self.assertEqual((ways, suspect), before)

    def test_leaves_and_local_suspect(self):
        plan = {"a": [], "task": [["a"]], "x": []}
        self.expect(plan, [], [])
        self.expect(plan, ["task"], ["task"])
        self.expect(plan, ["x", "a"], ["a", "task", "x"])

    def test_all_members_inside_any_one_complete_group(self):
        plan = {"end": [["a", "b"], ["c", "d"]], "a": [], "b": [], "c": [], "d": []}
        self.expect(plan, ["a", "b"], ["a", "b"])
        self.expect(plan, ["a", "c"], ["a", "c", "end"])
        self.expect(plan, ["d", "b"], ["b", "d", "end"])
        self.expect(plan, ["end"], ["end"])

    def test_two_losses_can_interact(self):
        plan = {"z": [["x"], ["y"]], "x": [], "y": []}
        self.expect(plan, ["x"], ["x"])
        self.expect(plan, ["y"], ["y"])
        self.expect(plan, ["y", "x"], ["x", "y", "z"])

    def test_overlap_and_redundant_superset(self):
        plan = {"a": [], "b": [], "c": [], "p": [["a", "b"], ["a", "c"]],
                "q": [["b"], ["a", "b"]]}
        self.expect(plan, ["a"], ["a", "p"])
        self.expect(plan, ["b"], ["b", "q"])
        self.expect(plan, ["b", "c"], ["b", "c", "p", "q"])

    def test_transitive_loss_and_late_recovery(self):
        plan = {"use": [["merge"]], "merge": [["copy", "permit"], ["backup"]],
                "backup": [["raw"]], "copy": [["raw"], ["other"]], "permit": [],
                "raw": [], "other": [], "free": []}
        for missing, expected in [
            (["raw"], ["backup", "raw"]),
            (["raw", "permit"], ["backup", "merge", "permit", "raw", "use"]),
            (["raw", "other"], ["backup", "copy", "merge", "other", "raw", "use"]),
            (["raw"], ["backup", "raw"]),
            ([], []),
        ]:
            snapshot, flags = json.loads(json.dumps([plan, missing]))
            self.expect(snapshot, flags, expected)

    def test_permutations_and_id_boundaries(self):
        maximum = "9" + "_.-" * 21
        plan = {"A": [], "a": [], maximum: [], "0": [["a", "A"], [maximum]]}
        for ways in (plan, {k: [option[::-1] for option in v[::-1]] for k, v in reversed(plan.items())}):
            self.expect(ways, ["a", maximum, "A"], ["0", maximum, "A", "a"])
            self.expect(ways, [maximum], [maximum])

    def test_no_aliasing_or_persistent_state(self):
        shared = ["a"]
        options = [shared]
        plan = {"a": [], "b": options, "c": options}
        result = affected(plan, shared)
        result.clear()
        self.assertEqual(shared, ["a"])
        self.expect(plan, shared, ["a", "b", "c"])
        self.expect(plan, [], [])

    def test_outer_and_inner_shapes(self):
        for bad in (None, 1, False, "a", 0.5, ("a",), [], {}):
            self.reject(bad, [])
        for bad in (None, 1, False, "a", 0.5, ("a",), {}, {"x": []}):
            self.reject({"a": []}, bad)
            self.reject({"a": [], "x": bad}, [])
            self.reject({"a": [], "x": [bad]}, [])
        self.reject({"a": [], "x": ["a"]}, [])
        self.reject({"a": [], "x": [[]]}, [])
        self.reject({"a": [], "x": [["a"], []]}, ["x"])

    def test_invalid_ids_everywhere(self):
        for value in ("", " ", "a!", "a\n", "a\r", "a/b", "a\x00", "a" * 65, ".a", "_", "-a",
                      "首", "a０", None, True, 1, 2.5, ("a",)):
            with self.subTest(value=value):
                self.reject({value: []}, [])
                self.reject({"a": []}, [value])
                self.reject({"a": [], "z": [[value]]}, [])
        for value in (["a"], {}, {"id": "a"}):
            self.reject({"a": []}, [value])
            self.reject({"a": [], "z": [[value]]}, [])

    def test_unknown_reference_even_if_other_route_works(self):
        self.reject({"a": []}, ["A"])
        self.reject({"a": [], "x": [["a"], ["missing"]]}, [])
        self.reject({"a": [], "x": [["a"], ["missing"]]}, ["x"])

    def test_all_forms_of_duplication(self):
        self.reject({"a": []}, ["a", "a"])
        self.reject({"a": [], "x": [["a", "a"]]}, [])
        self.reject({"a": [], "x": [["a"], ["a"]]}, [])
        self.reject({"a": [], "b": [], "x": [["a", "b"], ["b", "a"]]}, [])

    def test_cycles_in_unused_alternatives(self):
        self.reject({"x": [["x"]]}, [])
        self.reject({"a": [], "b": [["a"], ["c"]], "c": [["a"], ["b"]]}, [])
        self.reject({"x": [], "a": [["b"]], "b": [["c"]], "c": [["a"]]}, ["a", "b", "c"])

    def test_deep_chain_and_hidden_back_edge(self):
        keys = [str(i) for i in range(12_000)]
        plan = {a: [[b]] for a, b in zip(keys, keys[1:])}
        plan[keys[-1]] = []
        self.assertEqual(affected(plan, [keys[-1]]), sorted(keys))
        plan["safe"] = []
        plan[keys[-1]] = [["safe"], [keys[0]]]
        with self.assertRaises(ValueError):
            affected(plan, [])


if __name__ == "__main__":
    unittest.main()
