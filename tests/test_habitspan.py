"""Contract examples and strict shape tests for spans."""

from copy import deepcopy
import unittest

from corework.habitspan import spans


MAX = 2**63 - 1


class Text(str):
    pass


class Number(int):
    pass


class Table(list):
    pass


class Record(dict):
    pass


def row(key="j", base=1, actual=1):
    return {"id": key, "base": base, "actual": actual}


def part(names, a, b, one=False):
    return {"ids": names, "before": a, "after": b, "single": one}


class Runs(unittest.TestCase):
    def test_empty(self):
        self.assertEqual(spans([]), {"runs": [], "unknown": [], "normal": []})

    def test_zero_is_a_choice(self):
        rows = [row("9", 0, 0), row("8", MAX, 0), row("5", MAX, MAX)]
        self.assertEqual(spans(rows), {
            "normal": ["9", "5"], "unknown": [],
            "runs": [part(["8"], "normal", "normal", True)]})

    def test_rises_and_falls_form_one_run(self):
        data = [row("z"), row("Y", 0, MAX), row("a", MAX, 0), row("b", 3, 3)]
        self.assertEqual(spans(data), {
            "normal": ["z", "b"], "unknown": [],
            "runs": [part(["Y", "a"], "normal", "normal")]})

    def test_missing_cuts_and_is_never_skipped(self):
        data = [row("a"), row("c", 0, 1), row("g", 2, None), row("b", 1, None),
                row("f", 9, 8), row("q"), row("D", 1, 2), row("h")]
        self.assertEqual(spans(data), {
            "normal": ["a", "q", "h"], "unknown": ["g", "b"],
            "runs": [part(["c"], "normal", "unknown"),
                     part(["f"], "unknown", "normal"),
                     part(["D"], "normal", "normal", True)]})

    def test_open_edges(self):
        self.assertEqual(spans([row("x", 1, 3)])["runs"], [part(["x"], "edge", "edge")])
        data = [row("a", 1, 3), row("b"), row("c", 0, 1)]
        self.assertEqual(spans(data)["runs"], [part(["a"], "edge", "normal"),
                                               part(["c"], "normal", "edge")])

    def test_both_neighbors_unknown(self):
        data = [row("c", 1, None), row("d", 1, 2), row("e", 0, None)]
        self.assertEqual(spans(data)["runs"], [part(["d"], "unknown", "unknown")])

    def test_no_deviation(self):
        data = [row("x", 2, None), row("Z"), row("q", 0, None), row("1", MAX, MAX)]
        self.assertEqual(spans(data), {"runs": [], "normal": ["Z", "1"], "unknown": ["x", "q"]})

    def test_input_and_results_are_independent(self):
        data = [row("x", 0, 1), row("z", 1, None), row("p", 1, 2), row("v")]
        before = deepcopy(data)
        out = spans(data)
        other = spans(data)
        out["runs"][0]["ids"].append("s")
        out["unknown"].clear()
        out["normal"].clear()
        self.assertEqual(out["runs"][1]["ids"], ["p"])
        self.assertEqual(data, before)
        self.assertEqual(other, spans(before))

    def test_exact_id_limits_and_case(self):
        names = ["a", "A", "9" + "_.-" * 21, "x.7_M-"]
        self.assertEqual(spans([row(n) for n in names])["normal"], names)


class Rejection(unittest.TestCase):
    def check_bad(self, *cases):
        for entry in cases:
            with self.subTest(entry=entry):
                with self.assertRaises(ValueError):
                    spans(entry)

    def test_container_types(self):
        self.check_bad(None, 1, False, {}, (), "a", iter([]), Table([row()]))
        self.check_bad([None], [Record(row())], [[1, 1, 1]], [True])

    def test_exact_fields(self):
        for k in row():
            other = row()
            val = other.pop(k)
            self.check_bad([other], [{**other, Text(k): val}])
        self.check_bad([dict(row(), extra=1)], [{1: "x", "base": 1, "actual": None}])

    def test_invalid_names(self):
        for name in ("", ".", ".a", "_a", "-a", "a ", "a\n", "a/b", "x\0", "１",
                     "xß", "x" * 65, True, 1, None, Text("a"), []):
            self.check_bad([row(name)])

    def test_bad_durations_even_if_missing(self):
        for value in (True, False, Number(1), 1.0, "1", -1, MAX + 1, [], {}):
            self.check_bad([row("x", value, None)], [row("x", 0, value)])
        self.check_bad([row("x", None, None)])

    def test_reused_ids_across_missing(self):
        self.check_bad([row("z"), row("a", 2, None), row("z", 1, 2)],
                       [row("x", 2, None), row("x", 2, None)])

    def test_bad_tail_after_output_would_be_possible(self):
        data = [row("a"), row("b", 1, 2), row("c"), row("d", MAX + 1, 0)]
        before = deepcopy(data)
        self.check_bad(data)
        self.assertEqual(data, before)


if __name__ == "__main__":
    unittest.main()
