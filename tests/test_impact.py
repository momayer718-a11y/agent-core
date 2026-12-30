"""Contract and regression checks for the standalone impact function."""

import json
import unittest
from copy import deepcopy
from itertools import permutations

from corework.impact import impact


class ImpactTests(unittest.TestCase):
    def test_direction_transitive_and_detached(self):
        graph = {"label": ["mix"], "mix": ["red", "blue"], "other": [], "red": [], "blue": []}
        self.assertEqual(impact(graph, ["red"]), {
            "affected": ["label", "mix", "red"],
            "unaffected": ["blue", "other"],
            "paths": {"label": ["red", "mix", "label"], "mix": ["red", "mix"], "red": ["red"]},
        })
        self.assertEqual(impact(graph, ["label"])["affected"], ["label"])

    def test_empty_and_duplicate_change(self):
        graph = {"right": ["left"], "left": []}
        self.assertEqual(impact(graph, []), {
            "affected": [], "unaffected": ["left", "right"], "paths": {},
        })
        self.assertEqual(impact(graph, ["left", "left"]), impact(graph, ["left"]))
        self.assertEqual(impact(graph, ["right", "left"])["paths"], {
            "left": ["left"], "right": ["right"],
        })

    def test_shortest_before_lexicographic(self):
        graph = {"x": ["bridge", "z"], "bridge": ["a"], "a": [], "z": []}
        self.assertEqual(impact(graph, ["a", "z"])["paths"]["x"], ["z", "x"])

    def test_full_path_tie_break_not_nearest_parent(self):
        graph = {"end": ["b", "y"], "b": ["z"], "y": ["a"], "a": ["root"],
                 "z": ["root"], "root": []}
        self.assertEqual(impact(graph, ["root"])["paths"]["end"], ["root", "a", "y", "end"])
        self.assertEqual(impact(graph, ["z", "a"])["paths"]["end"], ["a", "y", "end"])

    def test_deterministic_output_order(self):
        rows = [("sink", ["b", "A"]), ("b", []), ("2", []), ("A", [])]
        expected = {"affected": ["A", "b", "sink"], "unaffected": ["2"],
                    "paths": {"A": ["A"], "b": ["b"], "sink": ["A", "sink"]}}
        for order in permutations(rows):
            for changes in (["b", "A"], ["A", "b", "A"]):
                graph = dict(order)
                for parents in (["b", "A"], ["A", "b"]):
                    graph["sink"] = parents
                    got = impact(graph, changes)
                    self.assertEqual(got, expected)
                    self.assertEqual(list(got["paths"]), got["affected"])

    def test_json_roundtrip_and_no_aliasing(self):
        parents = ["p"]
        graph = {"p": [], "x": parents, "y": parents, "z": ["y", "x"]}
        changes = ["p", "p"]
        original = deepcopy((graph, changes))
        out = impact(graph, changes)
        self.assertEqual(out, json.loads(json.dumps(out)))
        self.assertEqual((graph, changes), original)
        out["paths"]["x"].append("extra")
        out["paths"]["p"].clear()
        out["affected"].clear()
        self.assertEqual(out["paths"]["z"], ["p", "x", "z"])
        self.assertEqual((graph, changes), original)
        self.assertEqual(impact(graph, changes)["paths"]["x"], ["p", "x"])

    def test_ids_are_ascii_and_case_sensitive(self):
        keys = ["A", "a", "0a-_.", "Z" * 64, "A.A", "A-A", "A_A", "9"]
        out = impact({k: [] for k in keys}, keys)
        self.assertEqual(out["affected"], sorted(keys))
        for key in ("", ".A", "-1", "_A", "x" * 65, "a ", "a/b", "a\n", "a\x00",
                    " a", "雪", "２", "é", "KelK", "a\u2028"):
            with self.subTest(key=key):
                with self.assertRaises(ValueError):
                    impact({key: []}, [])
                with self.assertRaises(ValueError):
                    impact({"x": [key]}, [])
                with self.assertRaises(ValueError):
                    impact({"x": []}, [key])

    def test_bad_containers_and_field_types(self):
        for wrong in (None, True, 0, 1.0, "a", b"a", (), set()):
            with self.subTest(wrong=wrong):
                for graph, changes in ((wrong, []), ({"a": wrong}, []), ({"a": []}, wrong)):
                    with self.assertRaises(ValueError):
                        impact(graph, changes)
        for key in (None, False, 10.2, 0, b"x", ("x",), [], {}):
            with self.subTest(key=key):
                if not isinstance(key, (list, dict)):
                    with self.assertRaises(ValueError):
                        impact({"a": [], key: []}, [])
                with self.assertRaises(ValueError):
                    impact({"a": [key]}, [])
                with self.assertRaises(ValueError):
                    impact({"a": []}, [key])
        for graph, changes in (([], []), ({}, []), ({"a": {}}, []), ({"a": []}, {})):
            with self.assertRaises(ValueError):
                impact(graph, changes)

    def test_integrity_even_when_unreachable(self):
        for bad in ({"a": ["a"]}, {"a": ["b"], "b": ["a"]},
                    {"a": ["absent"]}, {"a": ["b", "b"], "b": []},
                    {"a": ["b"], "b": ["c"], "c": ["a", "clean"]}):
            for changes in ([], ["clean"]):
                with self.subTest(bad=bad, changes=changes):
                    with self.assertRaises(ValueError):
                        impact({"clean": [], **bad}, changes)

    def test_unknown_source_rejects_whole_request(self):
        with self.assertRaises(ValueError):
            impact({"old": []}, ["old", "new"])

    def test_update_graph_even_if_answer_stays_equal(self):
        before = {"a": [], "b": [], "ready": ["a"], "report": ["ready"]}
        after = {**before, "ready": ["b"]}
        self.assertIn("report", impact(before, ["a"])["affected"])
        self.assertNotIn("report", impact(after, ["a"])["affected"])
        self.assertNotIn("report", impact(before, ["b"])["affected"])
        self.assertEqual(impact(after, ["b"])["paths"]["report"], ["b", "ready", "report"])

    def test_old_edges_and_removed_vertices(self):
        old = {"permit": ["fact"], "fact": [], "view": ["permit"]}
        new = {"permit": [], "view": ["permit"]}
        self.assertIn("view", impact(old, ["fact"])["affected"])
        with self.assertRaises(ValueError):
            impact(new, ["fact"])
        self.assertEqual(impact(new, ["permit"])["affected"], ["permit", "view"])

    def test_cause_path_is_not_complete_dependency_data(self):
        graph = {"publish": ["red", "blue"], "red": [], "blue": []}
        first = impact(graph, ["red", "blue"])
        self.assertEqual(first["paths"]["publish"], ["blue", "publish"])
        self.assertIn("publish", impact(graph, ["red"])["affected"])

    def test_long_chains_without_recursion(self):
        ids = [f"v{i}" for i in range(20000)]
        graph = {key: [ids[i-1]] if i else [] for i,key in enumerate(ids)}
        self.assertEqual(impact(graph, [ids[-1]])["affected"], [ids[-1]])
        tail = ids[-2100:]
        out = impact(graph, [tail[0]])
        self.assertEqual(len(out["affected"]), len(tail))
        self.assertEqual(out["paths"][ids[-1]], tail)
        graph[ids[0]] = [ids[-1]]
        with self.assertRaises(ValueError):
            impact(graph, [])


if __name__ == "__main__":
    unittest.main()
