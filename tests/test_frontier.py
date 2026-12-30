"""Transferable tests for the public blocker API."""

from copy import deepcopy
import json
import unittest

from corework.frontier import locate


class FrontierTests(unittest.TestCase):
    def expect(self, graph, missing, want):
        before = deepcopy((graph, missing))
        got = locate(graph, missing)
        self.assertEqual((graph, missing), before)
        self.assertEqual(got, want)
        self.assertEqual(list(got), sorted(graph))
        self.assertEqual(json.loads(json.dumps(got)), want)

    def reject(self, graph, missing):
        before = deepcopy((graph, missing))
        with self.assertRaises(ValueError):
            locate(graph, missing)
        self.assertEqual((graph, missing), before)

    def test_empty_and_isolated(self):
        graph = {"z": [], "a": [], "T": ["a"]}
        self.expect(graph, [], {"T": [], "a": [], "z": []})
        self.expect(graph, ["z"], {"T": [], "a": [], "z": ["z"]})
        self.expect({"a": []}, ["a"], {"a": ["a"]})

    def test_hidden_problem_on_a_chain(self):
        graph = {"end": ["mid"], "mid": ["root"], "root": []}
        initial = {key: ["root"] for key in graph}
        self.expect(graph, ["root"], initial)
        self.expect(graph, ["end", "mid", "root"], initial)
        self.expect(graph, ["mid", "end"], {"end": ["mid"], "mid": ["mid"], "root": []})
        self.expect(graph, ["end"], {"end": ["end"], "mid": [], "root": []})

    def test_shared_paths_and_multiple_roots(self):
        graph = {
            "sink": ["left", "right", "x"], "left": ["z", "x"],
            "right": ["A", "x"], "z": [], "x": [], "A": [], "ok": [],
        }
        self.expect(graph, ["z", "left", "x", "sink", "A"], {
            "A": ["A"], "x": ["x"], "z": ["z"], "ok": [],
            "left": ["x", "z"], "right": ["A", "x"], "sink": ["A", "x", "z"],
        })

    def test_root_count_can_grow(self):
        graph = {"top": [], "m": ["top"], "n": ["top"], "out": ["m", "n"]}
        self.expect(graph, ["top", "m", "n", "out"], {k: ["top"] for k in graph})
        self.expect(graph, ["m", "n", "out"],
                    {"top": [], "m": ["m"], "n": ["n"], "out": ["m", "n"]})

    def test_local_problem_surfaces_on_only_one_arm(self):
        graph = {"a": [], "b": [], "m": ["a"], "join": ["b", "m"], "free": []}
        self.expect(graph, ["m", "b", "a"],
                    {"a": ["a"], "b": ["b"], "m": ["a"], "join": ["a", "b"], "free": []})
        self.expect(graph, ["m", "b"],
                    {"a": [], "b": ["b"], "m": ["m"], "join": ["b", "m"], "free": []})
        self.expect(graph, ["m", "a"],
                    {"a": ["a"], "b": [], "m": ["a"], "join": ["a"], "free": []})
        self.expect(graph, ["m"], {"a": [], "b": [], "m": ["m"], "join": ["m"], "free": []})

    def test_serialized_snapshots_can_split_after_same_clearance(self):
        graph = {"source": [], "local": ["source"], "output": ["local"]}
        cases = [["source"], ["source", "local"]]
        before, after = [], []
        for missing in cases:
            g, u = json.loads(json.dumps([graph, missing]))
            before.append(locate(g, u))
            u.remove("source")
            after.append(locate(g, u))
        self.assertEqual(before[0], before[1])
        self.assertEqual(after[0], {k: [] for k in graph})
        self.assertEqual(after[1], {"local": ["local"], "output": ["local"], "source": []})

    def test_order_invariance_and_id_boundaries(self):
        longest = "9" + "_.-" * 21
        graph = {"join": ["z", longest, "A", "a"], "z": [], longest: [], "A": [], "a": []}
        roots = ["z", "a", longest, "A"]
        want = {k: [k] for k in roots}
        want["join"] = [longest, "A", "a", "z"]
        self.expect(graph, roots, want)
        other = {key: deps[::-1] for key, deps in reversed(graph.items())}
        self.expect(other, roots[::-1], want)

    def test_no_aliases_inside_or_across_calls(self):
        shared = ["a"]
        graph = {"a": [], "p": shared, "q": shared, "r": [], "s": []}
        result = locate(graph, shared)
        result["p"].clear()
        result["r"].append("s")
        self.assertEqual(result["a"], ["a"])
        self.assertEqual(result["q"], ["a"])
        self.assertEqual(result["s"], [])
        self.assertEqual(shared, ["a"])
        self.expect(graph, shared, {"a": ["a"], "p": ["a"], "q": ["a"], "r": [], "s": []})

    def test_invalid_container_types(self):
        for value in (None, 1, 0.5, False, "a", ("a",), {}, []):
            self.reject(value, [])
        for value in (None, 1, 0.5, False, "a", ("a",), {}, {"a": []}):
            self.reject({"a": [], "b": value}, [])
            self.reject({"a": []}, value)

    def test_invalid_ids_at_every_position(self):
        for key in ("", " ", "a\n", "a\r", "a\x00", "a b", "1!", "a/", ".a", "-a", "_a",
                    "a" * 65, "字", "１", "xé", None, 1, True, 0.5, ("a",)):
            with self.subTest(key=key):
                self.reject({key: []}, [])
                self.reject({"a": [], "b": [key]}, [])
                self.reject({"a": []}, [key])
        for member in ([], {}, ["a"], {"id": "a"}):
            self.reject({"a": [], "b": [member]}, [])
            self.reject({"a": []}, [member])

    def test_duplicates_and_outside_references(self):
        self.reject({"a": [], "b": ["a", "a"]}, ["a"])
        self.reject({"a": []}, ["a", "a"])
        self.reject({"a": [], "b": ["A"]}, [])
        self.reject({"a": []}, ["A"])

    def test_cycles_in_unused_or_blocked_components(self):
        self.reject({"a": ["a"]}, [])
        self.reject({"ok": [], "a": ["b"], "b": ["a"]}, ["ok"])
        self.reject({"ok": [], "a": ["b", "ok"], "b": ["c"], "c": ["a"]},
                    ["ok", "a", "b", "c"])

    def test_long_reverse_chain(self):
        ids = [str(i) for i in range(12_000)]
        graph = {a: [b] for a, b in zip(ids, ids[1:])}
        graph[ids[-1]] = []
        self.assertEqual(locate(graph, ids), {key: [ids[-1]] for key in ids})
        graph[ids[-1]] = [ids[0]]
        with self.assertRaises(ValueError):
            locate(graph, [])


if __name__ == "__main__":
    unittest.main()
