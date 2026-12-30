"""Tests for the pure missing-release classifier."""

from copy import deepcopy
import json
import unittest

from corework.unseen import openings


TOP = (1 << 63) - 1


class OpeningTests(unittest.TestCase):
    def test_three_classes_and_priority_at_cutoff(self):
        takes = {"late-2": 8, "early": 3, "later": 9}
        spans = {"z": [0, 1], "A": [2, 2], "b": [0, 0], "R": [3, 9]}
        self.assertEqual(openings(takes, spans, {"A": 5, "z": 9, "R": 9}, 10), {
            "waiting": {"early": ["R"], "late-2": ["A", "R"], "later": ["A", "R", "z"]},
            "late": {"early": ["b"], "late-2": ["b"], "later": ["b"]},
        })

    def test_progression_at_inclusive_end(self):
        takes, spans = {"item": 2}, {"line": [0, 4]}
        for now, watermark, expected in [(5, 4, "waiting"), (6, 5, "waiting"), (7, 5, "late"),
                                         (7, None, "late"), (7, 6, None), (8, 7, None)]:
            through = {} if watermark is None else {"line": watermark}
            answer = openings(takes, spans, through, now)
            self.assertEqual(answer, {key: {"item": ["line"] if key == expected else []}
                                      for key in ("waiting", "late")})

    def test_zero_ticks_no_takes_and_zero_delay(self):
        empty = {"waiting": {}, "late": {}}
        self.assertEqual(openings({}, {"s": [0, TOP]}, {}, 0), empty)
        self.assertEqual(openings({}, {"s": [1, 1]}, {"s": 0}, 1), empty)
        self.assertEqual(openings({"a": 0}, {"s": [0, 0]}, {}, 1),
                         {"waiting": {"a": []}, "late": {"a": ["s"]}})
        self.assertEqual(openings({"a": 0}, {"s": [0, 0]}, {"s": 0}, 1),
                         {"waiting": {"a": []}, "late": {"a": []}})

    def test_unstarted_window_is_waiting(self):
        self.assertEqual(openings({"old": 1}, {"z": [99, 99]}, {"z": 3}, 4),
                         {"waiting": {"old": ["z"]}, "late": {"old": []}})

    def test_integer_boundary_without_enumerating_time(self):
        result = openings({"a": 0, "b": TOP-1}, {"x": [1, 1], "y": [0, 0]}, {"x": 1}, TOP)
        self.assertEqual(result, {"waiting": {"a": [], "b": ["x"]},
                                  "late": {"a": ["y"], "b": ["y"]}})
        self.assertEqual(openings({"a": 0}, {"x": [TOP, TOP]}, {}, TOP)["waiting"]["a"], ["x"])
        for takes, high in [({"a": 1}, TOP), ({"a": 0, "b": TOP-1}, 2)]:
            with self.assertRaises(ValueError):
                openings(takes, {"safe": [0, 0], "huge": [0, high]}, {"huge": TOP-1}, TOP)

    def test_stable_order_input_and_result_independence(self):
        names = ["r2", "r10", "R", "R_", "R.", "R-", "9" + "._-" * 21]
        args = [{"q2": 2, "q10": 2, "q1": 0}, dict.fromkeys(names, [2, 3]), {"R.": 1}]
        saved = deepcopy(args)
        answer = openings(*args, 4)
        self.assertEqual(list(answer["waiting"]), ["q1", "q10", "q2"])
        self.assertEqual(answer["waiting"]["q2"], sorted(names))
        self.assertEqual(answer["late"]["q1"], sorted(names))
        reversed_args = [dict(reversed(list(d.items()))) for d in args]
        self.assertEqual(json.dumps(answer), json.dumps(openings(*reversed_args, 4)))
        answer["waiting"]["q2"].clear()
        self.assertEqual(answer["waiting"]["q10"], sorted(names))
        self.assertEqual(openings(*args, 4)["waiting"]["q2"], sorted(names))
        self.assertEqual(args, saved)

    def test_equal_dates_and_one_tick_on_either_side_of_seal(self):
        got = openings({"a": 3, "b": 3, "c": 4, "d": 5}, {"s": [1, 2]}, {"s": 5}, 7)
        self.assertEqual(got["late"], {"a": [], "b": [], "c": ["s"], "d": []})
        self.assertEqual(got["waiting"], {"a": [], "b": [], "c": [], "d": ["s"]})

    def test_invalid_mappings(self):
        for bad in (None, False, 1, 1.0, "", [], ()):
            for i in range(3):
                args = [{}, {"s": [0, 0]}, {}, 1]
                args[i] = bad
                with self.subTest(bad=bad, index=i), self.assertRaises(ValueError):
                    openings(*args)
        with self.assertRaises(ValueError):
            openings({}, {}, {}, 0)

    def test_source_and_take_names_can_coincide(self):
        result = openings({"a.": 0}, {"a.": [0, 0]}, {"a.": 0}, 1)
        self.assertEqual(result["late"]["a."], [])

    def test_invalid_ids_everywhere(self):
        for invalid in ("", "_a", "a b", " a", "a/b", "a:b", "a\n", "A\x00x",
                        "β", "x０", "a"*65, 1, True, 0.5, None, ("id",)):
            with self.subTest(invalid=invalid):
                with self.assertRaises(ValueError):
                    openings({"a": 1, invalid: 0}, {"L": [0, 1]}, {}, 2)
                with self.assertRaises(ValueError):
                    openings({}, {"a": [0, 0], invalid: [0, 0]}, {}, 2)
                with self.assertRaises(ValueError):
                    openings({}, {"a": [0, 0]}, {invalid: 1}, 2)

    def test_invalid_numeric_types_and_ranges(self):
        for bad in (True, False, None, -1, TOP + 1, 10**100, 0.0, "2", [], {}):
            for position in range(5):
                args = [{"item": 0}, {"s": [0, 1]}, {"s": 0}, 3]
                if position == 0:
                    args[0]["item"] = bad
                elif position < 3:
                    args[1]["s"][position-1] = bad
                elif position == 3:
                    args[2]["s"] = bad
                else:
                    args[3] = bad
                with self.subTest(bad=bad, position=position), self.assertRaises(ValueError):
                    openings(*args)

    def test_malformed_or_backward_windows(self):
        for span in (None, 1, True, "00", [], [0], [0, 0, 0], {"a": 0, "b": 2},
                     (0, 1), [2, 1], [0, []]):
            with self.subTest(span=span), self.assertRaises(ValueError):
                openings({}, {"ok": [0, 0], "bad": span}, {}, 0)

    def test_future_and_unknown_seals(self):
        for t in (4, 5):
            with self.assertRaises(ValueError):
                openings({"a": 1, "x": t}, {"x": [0, 1]}, {}, 4)
            with self.assertRaises(ValueError):
                openings({}, {"x": [0, 1]}, {"x": t}, 4)
        with self.assertRaises(ValueError):
            openings({}, {"x": [0, 1]}, {"y": 0}, 1)

    def test_large_closed_prefix(self):
        takes = {str(i): i for i in range(10000)}
        spans = {f"s{j}": [0, 2] for j in range(1000)}
        result = openings(takes, spans, dict.fromkeys(spans, 10000), 10001)
        self.assertEqual(sum(map(len, result["late"].values())), 0)
        self.assertEqual(sum(map(len, result["waiting"].values())), 1000)
        self.assertEqual(result["waiting"]["9999"], sorted(spans))


if __name__ == "__main__":
    unittest.main()
