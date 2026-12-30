"""Public contract and regression cases for shortest distinguishing words."""

from copy import deepcopy
from itertools import permutations
import json
import unittest

from corework.lookahead import diverge


def line(n):
    rows = {str(i): {"step": ["tick", str(i+1)]} for i in range(n)}
    rows[str(n)] = {"step": ["end", str(n)]}
    rows["stay"] = {"step": ["tick", "stay"]}
    return rows


def equal_pair():
    return {
        "A": {"q": ["a", "B"], "Q": ["b", "A"]},
        "B": {"Q": ["b", "B"], "q": ["a", "A"]},
    }


def contest():
    return {
        "a": {"z": ["ok", "c"], "b": ["ok", "c"]},
        "b": {"z": ["ok", "d"], "b": ["ok", "d"]},
        "c": {"z": ["ok", "c"], "b": ["ok", "c"]},
        "d": {"z": ["no", "c"], "b": ["no", "c"]},
    }


class Words(unittest.TestCase):
    def test_singleton(self):
        self.assertIsNone(diverge(line(1), ["0"]))

    def test_equivalent_cycles(self):
        self.assertIsNone(diverge(equal_pair(), ["B", "A"]))

    def test_merging_inputs_never_split(self):
        table = line(1)
        table["stay"]["step"][1] = "1"
        self.assertIsNone(diverge(table, ["0", "stay"]))

    def test_difference_survives_merging_transition(self):
        table = {"X": {"q": ["a", "Z"]}, "Y": {"q": ["b", "Z"]},
                 "Z": {"q": ["a", "Z"]}}
        self.assertEqual(diverge(table, ["X", "Y"]), ["q"])

    def test_two_steps_and_lexical_tie(self):
        self.assertEqual(diverge(contest(), ["a", "b"]), ["b", "b"])

    def test_shorter_beats_lexical(self):
        table = contest()
        table["a"]["z"][0] = "different"
        self.assertEqual(diverge(table, ["a", "b"]), ["z"])

    def test_some_pair_is_enough(self):
        table = equal_pair()
        table["C"] = {"Q": ["b", "C"], "q": ["split", "C"]}
        for candidates in permutations(table):
            self.assertEqual(diverge(table, list(candidates)), ["q"])

    def test_later_pair_has_smaller_word(self):
        rows = {s: {q: ["same", s] for q in ("z", "a")} for s in "XYZ"}
        rows["Y"]["z"][0] = "other"
        rows["Z"]["a"][0] = "other"
        for order in permutations(rows):
            self.assertEqual(diverge(rows, list(order)), ["a"])

    def test_later_pair_changes_second_letter(self):
        table = contest()
        table["e"] = {"z": ["ok", "c"], "b": ["ok", "f"]}
        table["f"] = {"z": ["ok", "c"], "b": ["no", "c"]}
        table["d"]["b"][0] = "ok"
        for order in permutations("abe"):
            self.assertEqual(diverge(table, list(order)), ["b", "b"])

    def test_ascii_order_and_identifier_boundaries(self):
        names = ["d2", "d10", "D", "0.x", "Z_1", "z"*64]
        for i in range(len(names)):
            keys = list(reversed(sorted(names)[i:]))
            table = {s: {q: [s, s] for q in keys} for s in ("1", "a-_.")}
            self.assertEqual(diverge(table, ["a-_.", "1"]), [min(keys)])

    def test_long_chain_is_iterative(self):
        self.assertEqual(diverge(line(20000), ["0", "stay"]), ["step"]*20001)

    def test_large_equivalent_set(self):
        t = {str(i): {"x": ["same", str((i + 7) % 12000)]} for i in range(12000)}
        self.assertIsNone(diverge(t, list(t)))

    def test_no_mutation_or_cached_result(self):
        args = [contest(), ["a", "b"]]
        before = deepcopy(args)
        result = diverge(*args)
        result.clear()
        self.assertEqual(args, before)
        self.assertEqual(diverge(*args), ["b", "b"])
        self.assertEqual(diverge(*json.loads(json.dumps(args))), ["b", "b"])


class Rejections(unittest.TestCase):
    def test_model_and_row(self):
        for m in (None, True, "", 2, [], {}, {"A": {}}, {"A": []}, {"A": None}):
            with self.subTest(m=m), self.assertRaises(ValueError):
                diverge(m, ["A"])

    def test_same_request_set_required(self):
        for row in ({"q": ["a", "A"]}, {"q": ["a", "A"], "R": ["b", "A"]}):
            m = equal_pair()
            m["B"] = row
            with self.assertRaises(ValueError):
                diverge(m, ["A"])

    def test_unreachable_invalid_edge_even_for_singleton(self):
        for edge in [None, "ab", (), ("a", "B"), [], ["a"], ["a", "B", "x"],
                     ["a", "C"], ["a", False], ["a", {}], [[], "B"], {"a": "B"}]:
            m = equal_pair()
            m["B"]["q"] = edge
            with self.subTest(edge=edge), self.assertRaises(ValueError):
                diverge(m, ["A"])

    def test_candidate_list(self):
        for states in (None, {}, True, "", "A", ("A",), [], ["A", "A"], ["A", "C"],
                       [False], [1], [["A"]], ["A", {"x": "B"}]):
            with self.subTest(states=states), self.assertRaises(ValueError):
                diverge(equal_pair(), states)

    def test_bad_names_everywhere(self):
        for item in ("", " x", "x ", "a\n", "a\x00", "a/b", "a:b", "_a", ".a", "-a",
                     "a"*65, "K", "０", "汉", True, 1, 1.0, None):
            inputs = [({item: {"q": ["ok", item]}}, [item]),
                      ({"A": {item: ["ok", "A"]}}, ["A"]),
                      ({"A": {"q": [item, "A"]}}, ["A"]),
                      ({"A": {"q": ["ok", item]}}, ["A"]),
                      (equal_pair(), [item])]
            for args in inputs:
                before = deepcopy(args)
                with self.subTest(item=item), self.assertRaises(ValueError):
                    diverge(*args)
                self.assertEqual(args, before)


if __name__ == "__main__":
    unittest.main()
