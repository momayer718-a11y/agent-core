"""Contract tests for historical bounds and their read-only consumer."""

from copy import deepcopy
import unittest

from corework.envelope import bounds, breaches


def limits(channels, low, high):
    return {"channels": channels, "low": low, "high": high}


class EnvelopeTests(unittest.TestCase):
    def setUp(self):
        self.history = [{"b": 5, "A": -4}, {"A": -2, "b": 8}]
        self.profile = [limits(["A"], -4, -2), limits(["A", "b"], -10, -9),
                        limits(["b"], 5, 8)]
        self.current = {"A": -2, "b": 8}

    def test_signed_difference_on_paired_samples(self):
        self.assertEqual(bounds(self.history), self.profile)
        self.assertEqual(bounds(self.history[::-1] + self.history), self.profile)
        self.assertEqual(breaches(self.profile, {"A": -4, "b": 8}), [["A", "b"]])
        self.assertEqual(breaches(self.profile, {"A": -2, "b": 5}), [["A", "b"]])

    def test_singleton_and_large_integers(self):
        value = 1 << 400
        self.assertEqual(bounds([{"0": -value}]), [limits(["0"], -value, -value)])
        pair = bounds([{"B": -value, "A": value}, {"A": -value, "B": value}])
        self.assertEqual(pair[1], limits(["A", "B"], -2 * value, 2 * value))
        self.assertEqual(breaches(pair, {"A": value, "B": -value}), [])

    def test_endpoints_and_adjacent_values(self):
        for row in self.history:
            self.assertEqual(breaches(self.profile, row), [])
        profile = bounds([{"x": -1}, {"x": 1}])
        for x in (-2, -1, 0, 1, 2):
            self.assertEqual(breaches(profile, {"x": x}), [["x"]] if abs(x) > 1 else [])

    def test_marginal_and_pair_order(self):
        profile = bounds([{"C": 0, "A": 0, "B": 0}])
        order = [["A"], ["A", "B"], ["A", "C"], ["B"], ["B", "C"], ["C"]]
        self.assertEqual([item["channels"] for item in profile], order)
        self.assertEqual(breaches(profile, {"B": -4, "A": 1, "C": 2}), order)
        self.assertEqual(breaches(profile, {"B": 3, "C": 3, "A": 3}),
                         [["A"], ["B"], ["C"]])

    def test_ascii_and_prefixes(self):
        keys = ["a0", "0", "a", "a.", "a_", "Z", "a-", "b" * 64]
        profile = bounds([dict.fromkeys(keys, 0)])
        self.assertEqual([r["channels"][0] for r in profile if len(r["channels"]) == 1],
                         ["0", "Z", "a", "a-", "a.", "a0", "a_", "b" * 64])
        self.assertEqual(len(profile), 36)
        self.assertEqual(breaches(profile, dict.fromkeys(reversed(keys), 0)), [])

    def test_inputs_and_return_values_are_independent(self):
        before = deepcopy((self.history, self.profile, self.current))
        result = bounds(self.history)
        result[0]["channels"].append("changed")
        result[1]["low"] = 0
        current = {"A": -2, "b": 5}
        answer = breaches(self.profile, current)
        answer[0].clear()
        self.assertEqual(breaches(self.profile, current), [["A", "b"]])
        self.assertEqual(current, {"A": -2, "b": 5})
        self.assertEqual((self.history, self.profile, self.current), before)

    def test_shapes(self):
        for bad in (None, {}, [], self.current, (self.current,), "x", True, 0, iter([])):
            with self.assertRaises(ValueError):
                bounds(bad)
        for row in (None, [], {}, 1, False, "x", (("A", -2), ("b", 8))):
            with self.assertRaises(ValueError):
                bounds([row])
            with self.assertRaises(ValueError):
                bounds(self.history + [row])
            with self.assertRaises(ValueError):
                breaches(self.profile, row)

    def test_channel_set_must_be_exact(self):
        for row in ({"A": 1}, {"A": 1, "c": 2}, {"A": 1, "b": 2, "c": 3}):
            with self.assertRaises(ValueError):
                bounds(self.history + [row])
            with self.assertRaises(ValueError):
                breaches(self.profile, row)

    def test_channel_names_are_complete_ascii_ids(self):
        for name in ("", "_a", ".a", "-f", " a", "a ", "a\n", "a\x00", "a/", "a:b",
                     "Ａ", "é", "１", "x" * 65, None, True, 4):
            with self.subTest(name=name):
                with self.assertRaises(ValueError):
                    bounds([{name: 3}])
                with self.assertRaises(ValueError):
                    breaches([limits([name], 2, 3)], {name: 2})

    def test_readings_are_strict_integers(self):
        for bad in (None, True, False, 1.0, "0", {}, []):
            bad_row = {"A": -3, "b": bad}
            with self.assertRaises(ValueError):
                bounds(self.history + [bad_row])
            with self.assertRaises(ValueError):
                breaches(self.profile, bad_row)

    def test_no_repair_by_sorting_or_deduplicating(self):
        a, ab, b = self.profile
        for invalid in ([], None, False, 7, "xxx", {}, tuple(self.profile), [a, b],
                        [a, ab, b, b], [a, b, ab], [a, ab, a], [b, ab, a]):
            with self.assertRaises(ValueError):
                breaches(invalid, self.current)

    def test_profile_fields(self):
        _, ab, _ = self.profile
        for bad in (None, 0, True, [], {}, "span", {**ab, "extra": 3},
                    *({k: v for k, v in ab.items() if k != key} for key in ab)):
            with self.assertRaises(ValueError):
                breaches([self.profile[0], bad, self.profile[-1]], self.current)

    def test_profile_members(self):
        for wrong in (None, 1, True, {}, "Ab", [], ("A", "b"), ["A"], ["b", "A"],
                      ["A", "A"], ["A", "c"], ["A", "b", "c"], ["A", []], ["A", 4]):
            with self.assertRaises(ValueError):
                breaches([self.profile[0], limits(wrong, -10, -9), self.profile[2]], self.current)

    def test_bad_intervals_even_after_a_breach(self):
        for value in (None, False, True, 0.0, "0", [], {}):
            for pair in ((value, 100), (-100, value)):
                bad = self.profile[:2] + [limits(["b"], *pair)]
                before = deepcopy(bad)
                with self.assertRaises(ValueError):
                    breaches(bad, {"A": 999, "b": 8})
                self.assertEqual(bad, before)
        with self.assertRaises(ValueError):
            breaches(self.profile[:2] + [limits(["b"], 8, 7)], self.current)

    def test_no_reconstruction_requirement(self):
        # Complete, ordered and well typed, but no row realizes all intervals.
        supplied = [limits(["a"], 0, 0), limits(["a", "b"], 1, 1), limits(["b"], 0, 0)]
        self.assertEqual(breaches(supplied, {"a": 0, "b": 0}), [["a", "b"]])

    def test_many_channels(self):
        row = {f"c{i}": i - 80 for i in range(160)}
        profile = bounds([row])
        self.assertEqual(len(profile), 12880)
        moved = {k: v + 10 for k, v in row.items()}
        self.assertEqual(breaches(profile, moved), [[k] for k in sorted(row)])


if __name__ == "__main__":
    unittest.main()
