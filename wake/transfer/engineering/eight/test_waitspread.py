"""Integration contract for cross-setting regrets."""

from copy import deepcopy
import json
import unittest

from waitspread import regrets


LIMIT = 2**63-1


def row(name, *values):
    return {"id": name, "costs": list(values)}


def result(best, *items):
    return {"best": best, "scores": [
        {"id": name, "worst": worst, "where": list(where)}
        for name, worst, where in items]}


class Number(int):
    pass


class Text(str):
    pass


class Sequence(list):
    pass


class Record(dict):
    pass


class TestWaitSpread(unittest.TestCase):
    def bad(self, *args):
        with self.assertRaises(ValueError):
            regrets(*args)

    def test_empty_rows(self):
        self.assertEqual(regrets(["b", "a"], []), result([]))
        self.bad([], [])
        self.bad(["a", "a"], [])
        self.bad(["."], [])

    def test_one_action_includes_all_zero_witnesses(self):
        rows = [row("x", LIMIT), row("B", 0), row("a", 27)]
        self.assertEqual(regrets(["x"], rows),
                         result(["x"], ("x", 0, ["x", "B", "a"])))

    def test_single_row_and_tied_minima(self):
        self.assertEqual(regrets(["Z", "a", "A"], [row("r", 2, 3, 2)]),
                         result(["Z", "A"], ("Z", 0, ["r"]), ("a", 1, ["r"]),
                                ("A", 0, ["r"])))

    def test_nonmonotone_maxima_and_ties(self):
        rows = [row("p", 5, 2, 2), row("z", 8, 3, 0), row("y", 11, 6, 3),
                row("f", 1, 0, 3), row("a", 2, 0, 3)]
        self.assertEqual(regrets(["c", "b", "a"], rows), result(
            ["b", "a"], ("c", 8, ["z", "y"]), ("b", 3, ["z", "y"]),
            ("a", 3, ["f", "a"])))

    def test_not_largest_cost_or_lowest_total(self):
        rows = [row("first", 101, 100, 105), row("other", 1, 4, 0)]
        self.assertEqual(regrets(["x", "y", "z"], rows),
                         result(["x"], ("x", 1, ["first", "other"]),
                                ("y", 4, ["other"]), ("z", 5, ["first"])))
        self.assertEqual(regrets(["x", "y"], [row("a", 0, 2), row("b", 0, 2),
                                               row("c", 3, 0)])["best"], ["y"])

    def test_all_flat_preserves_every_order(self):
        self.assertEqual(regrets(["r", "B"], [row("z", 0, 0), row("B", 10, 10)]),
                         result(["r", "B"], ("r", 0, ["z", "B"]), ("B", 0, ["z", "B"])))

    def test_largest_excess(self):
        rows = [row("b", LIMIT, 0), row("a", 0, LIMIT)]
        self.assertEqual(regrets(["b", "a"], rows),
                         result(["b", "a"], ("b", LIMIT, ["b"]), ("a", LIMIT, ["a"])))

    def test_offset_independence(self):
        a = ["a", "b", "c"]
        self.assertEqual(regrets(a, [row("2", 7, 4, 0), row("1", 0, 1, 2)]),
                         regrets(a, [row("2", LIMIT, LIMIT-3, LIMIT-7),
                                     row("1", 310, 311, 312)]))

    def test_independent_lists_and_json(self):
        a, data = ["x", "y"], [row("x", 7, 7)]
        data.append(dict(id="y", costs=data[0]["costs"]))
        original = deepcopy((a, data))
        answer = regrets(a, data)
        expected = deepcopy(answer)
        self.assertEqual(expected, json.loads(json.dumps(expected)))
        answer["scores"][0]["where"].clear()
        answer["best"].append("q")
        self.assertEqual(answer["scores"][1]["where"], ["x", "y"])
        self.assertEqual((a, data), original)
        self.assertEqual(regrets(a, data), expected)

    def test_fresh_empty_output(self):
        answer = regrets(["q"], [])
        answer["best"].append("q")
        self.assertEqual(answer["scores"], [])
        self.assertEqual(regrets(["q"], []), result([]))

    def test_fresh_after_changed_costs(self):
        args = ["x", "y"], [row("p", 0, 1)]
        self.assertEqual(regrets(*args)["best"], ["x"])
        args[1][0]["costs"].reverse()
        self.assertEqual(regrets(*args)["best"], ["y"])

    def test_valid_names(self):
        names = ["Z", "z", "0", "0._-z", "a.", "7"*64]
        data = [row(n, *([0]*len(names))) for n in names]
        self.assertEqual(regrets(names, data)["best"], names)

    def test_invalid_names_both_domains(self):
        for x in ("", "x"*65, ".x", "_9", "-y", "x\n", "x/", "x ", "x\0", "一",
                  "１２", "٤", b"x", None, 1, [], Text("x")):
            self.bad([x], [])
            self.bad(["x"], [row(x, 0)])

    def test_duplicates_both_domains(self):
        self.bad(["a", "b", "a"], [row("z", 1, 2, 3)])
        self.bad(["p"], [row("q", 0), row("z", 0), row("q", 1)])

    def test_list_shapes(self):
        for x in (None, "", (), {}, 1, False, Sequence(["x"]), iter(["y"])):
            self.bad(x, [])
            self.bad(["x"], x)
        for x in (None, "1", (1,), {}, True, 1, Sequence([1]), range(1)):
            self.bad(["x"], [dict(id="s", costs=x)])

    def test_ragged_rows(self):
        for values in ([], [1], [1, 2, 3]):
            self.bad(["x", "y"], [row("a", 1, 2), row("b", *values)])

    def test_shape_and_key_types(self):
        good = row("q", 1)
        for x in (None, [], "", 0, False, {}, Record(good), dict(good, extra=None),
                  {"id": "s"}, {"costs": [1]}, {"id": "s", 1: [1]},
                  {Text("id"): "s", "costs": [1]}, {"id": "s", Text("costs"): [1]}):
            self.bad(["x"], [x])

    def test_strict_costs(self):
        for x in (True, False, Number(1), -1, 2**63, 2**128, 1.0, "2", None, [], {}):
            self.bad(["x", "y"], [row("a", 0, LIMIT), row("b", LIMIT, x)])

    def test_invalid_suffix_after_maximal_regret(self):
        rows = [row("i", 0, LIMIT), row("j", LIMIT, 0), row("k", 0, -1)]
        before = deepcopy(rows)
        self.bad(["x", "y"], rows)
        self.assertEqual(rows, before)

    def test_cycles_are_rejected(self):
        ring = []
        ring.append(ring)
        self.bad(ring, [])
        self.bad(["x"], ring)
        self.bad(["x"], [dict(id="p", costs=ring)])


if __name__ == "__main__":
    unittest.main()
