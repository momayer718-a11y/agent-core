"""Contract tests for the field-by-field receipt projection."""

from copy import deepcopy
from itertools import permutations
import unittest

from corework.splitlog import asof

TOP = (1 << 63) - 1
EMPTY = {"left": {}, "right": {}}


def event(arm="left", job="q", kind="arrive", value=0, seen=0):
    return dict(arm=arm, id=job, kind=kind, value=value, seen=seen)


class Number(int):
    pass


class Word(str):
    pass


class Bag(list):
    pass


class Mapping(dict):
    pass


class Projection(unittest.TestCase):
    def test_empty_and_first_tick(self):
        self.assertEqual(asof([], TOP), EMPTY)
        self.assertEqual(asof([event()], 0), EMPTY)
        self.assertEqual(asof([event()], 1),
                         {"left": {"q": {"arrive": [0, 0]}}, "right": {}})

    def test_each_cut_and_each_arm(self):
        events = [event("right", "a", "wait", 7, 1), event("left", "a", "arrive", 0, 2),
                  event("left", "a", "wait", 0, 2), event("right", "b", "done", 3, 9)]
        self.assertEqual(asof(events, 1), EMPTY)
        r = {"a": {"wait": [7, 1]}}
        self.assertEqual(asof(events, 2), {"left": {}, "right": r})
        l = {"a": {"arrive": [0, 2], "wait": [0, 2]}}
        self.assertEqual(asof(events, 3), {"left": l, "right": r})
        self.assertEqual(asof(events, 9), {"left": l, "right": r})
        self.assertEqual(asof(events, 10),
                         {"left": l, "right": {**r, "b": {"done": [3, 9]}}})

    def test_independent_fields_not_a_physical_validator(self):
        fields = {"arrive": 7, "wait": TOP, "send": 2, "done": 1, "known": 0}
        rows = [event(kind=k, value=v, seen=7) for k, v in fields.items()]
        want = {k: [v, 7] for k, v in fields.items()}
        for order in permutations(rows):
            self.assertEqual(asof(list(order), 8), {"left": {"q": want}, "right": {}})
        self.assertEqual(asof([event(kind="known")], 1),
                         {"left": {"q": {"known": [0, 0]}}, "right": {}})

    def test_wait_is_a_duration(self):
        for kind in ("arrive", "send", "done", "known"):
            self.assertRaises(ValueError, asof, [event(kind=kind, value=1)], 0)
        self.assertEqual(asof([event(kind="wait", value=TOP)], 1)["left"]["q"],
                         {"wait": [TOP, 0]})

    def test_top_and_strict_exclusion(self):
        rows = [event(value=TOP-1, seen=TOP-1), event(kind="done", value=TOP, seen=TOP)]
        self.assertEqual(asof(rows, TOP), {"left": {"q": {"arrive": [TOP-1, TOP-1]}},
                                           "right": {}})
        self.assertEqual(asof(rows, TOP-1), EMPTY)

    def test_numeric_domain(self):
        for bad in (None, 0.0, 1.0, "1", True, False, -1, TOP+1, 10**300, [], {}, Number(1)):
            with self.subTest(bad=repr(bad)):
                self.assertRaises(ValueError, asof, [], bad)
                self.assertRaises(ValueError, asof, [event(seen=bad)], 0)
                for kind in ("wait", "done"):
                    self.assertRaises(ValueError, asof, [event(kind=kind, value=bad, seen=TOP)], 1)

    def test_exact_containers(self):
        for invalid in (None, True, (), "events", {}, 1, Bag([event()]), (event(),), iter([])):
            self.assertRaises(ValueError, asof, invalid, 1)
        for invalid in (None, False, 1.0, list(event().items()), "", Mapping(event())):
            self.assertRaises(ValueError, asof, [invalid], 0)

    def test_strict_keys_and_extra_or_missing_fields(self):
        for name in event():
            row = event()
            v = row.pop(name)
            self.assertRaises(ValueError, asof, [row], 1)
            for bad in (Word(name), name.upper(), 0, b"seen", None):
                self.assertRaises(ValueError, asof, [{**row, bad: v}], 1)
        self.assertRaises(ValueError, asof, [{**event(), "other": 1}], 0)

    def test_exact_strings(self):
        for key, valid in (("kind", "arrive"), ("id", "q"), ("arm", "left")):
            for value in (Word(valid), valid.encode(), 0, True, [], {}, None):
                self.assertRaises(ValueError, asof, [{**event(), key: value}], 0)
        for value in ("LEFT", "left ", "", "base", "trial", "left\n"):
            self.assertRaises(ValueError, asof, [event(arm=value)], 0)
        for value in ("Done", "done ", "delay", "", "seen", "send\n"):
            self.assertRaises(ValueError, asof, [event(kind=value)], 0)

    def test_ids(self):
        good = ["a", "A", "0", "a_0.-", "1"+"."*63, "a"*64]
        self.assertEqual(set(asof([event(job=j) for j in good], 1)["left"]), set(good))
        for job in ("a"*65, "", ".x", "-x", "_", "a b", " x", "a/b", "a\\b", "a\n",
                    "i\x00", "é", "字", "Ａ", "𝟘", "\x7f", "x\x1b[2J", "z\u200b", "\udfff"):
            self.assertRaises(ValueError, asof, [event(job=job)], TOP)

    def test_duplicate_granularity(self):
        a = event()
        rows = [a, event(kind="done"), event(arm="right"), event(job="Q")]
        self.assertEqual(len(asof(rows, 1)["left"]["q"]), 2)
        for repeated in (a, dict(a), event(value=2, seen=3)):
            self.assertRaises(ValueError, asof, rows+[repeated], 0)
            self.assertRaises(ValueError, asof, rows+[repeated], 1)

    def test_later_rows_also_validated(self):
        prefix = [event(), event(arm="right", kind="send", seen=8)]
        for bad in (event(job="x", seen=7), event(kind="done", value=10, seen=9),
                    event(seen=10), event(kind="wait", value=False, seen=12),
                    {**event(job="x", seen=9), "extra": 3}):
            rows = prefix+[bad]
            before = deepcopy(rows)
            self.assertRaises(ValueError, asof, rows, 1)
            self.assertEqual(rows, before)

    def test_no_aliasing(self):
        rows = [event(), event(arm="right"), event(kind="wait")]
        sample = deepcopy(rows)
        one = asof(rows, 1)
        two = asof(rows, 1)
        self.assertEqual(rows, sample)
        self.assertEqual(one, two)
        one["left"]["q"]["arrive"][0] = 8
        self.assertEqual(one["left"]["q"]["wait"], [0, 0])
        self.assertEqual(one["right"]["q"]["arrive"], [0, 0])
        del one["right"]["q"]
        self.assertEqual(two, asof(rows, 1))
        self.assertEqual(rows, sample)
        rows[0]["value"] = 3
        self.assertEqual(two["left"]["q"]["arrive"], [0, 0])
        blank = asof([], 0)
        blank["left"]["x"] = {}
        self.assertEqual(blank["right"], {})
        self.assertEqual(asof([], 0), EMPTY)

    def test_receipt_not_event_order(self):
        rows = [event(kind="known", value=6, seen=6), event(kind="done", value=2, seen=9),
                event(kind="arrive", seen=11)]
        self.assertEqual(asof(rows, 9)["left"]["q"], {"known": [6, 6]})
        self.assertEqual(asof(rows, 11)["left"]["q"], {"known": [6, 6], "done": [2, 9]})

    def test_large_log_and_unseen_suffix(self):
        rows = [event(job=str(i), value=i, seen=i) for i in range(100_000)]
        got = asof(rows, 99999)
        self.assertEqual(len(got["left"]), 99999)
        self.assertEqual(got["left"]["99998"]["arrive"], [99998, 99998])
        self.assertNotIn("99999", got["left"])
        self.assertRaises(ValueError, asof, rows+[rows[-1]], 0)


if __name__ == "__main__":
    unittest.main()
