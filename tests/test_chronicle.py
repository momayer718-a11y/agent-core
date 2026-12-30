"""Contract checks for strict arrival boundaries and inclusive completeness."""

from copy import deepcopy
from itertools import permutations
import json
import unittest

from corework.chronicle import as_seen


LIMIT = 2**63-1
EMPTY = {"takes": {}, "releases": {}, "through": {}, "take_through": -1}


def event(op, eid, tick=0, seen=0, source="s"):
    row = {"op": op, "id": eid, "tick": tick, "seen": seen}
    if op in ("release", "seal"):
        row["source"] = source
    return row


class ChronicleTests(unittest.TestCase):
    def test_empty_and_strict_zero(self):
        self.assertEqual(as_seen([], 0), EMPTY)
        self.assertEqual(as_seen([], LIMIT), EMPTY)
        rows = [event("take", "a"), event("release", "b"),
                event("seal", "c"), event("close", "d")]
        self.assertEqual(as_seen(rows, 0), EMPTY)
        self.assertEqual(as_seen(rows, 1), {"takes": {"a": 0}, "releases": {"b": ["s", 0]},
                                            "through": {"s": 0}, "take_through": 0})

    def test_strict_cut_and_latest_visible_declarations(self):
        rows = [event("take", "t", 1, 2), event("release", "r", 3, 3),
                event("close", "c", 1, 4), event("seal", "s", 3, 4),
                event("close", "d", 4, 5), event("seal", "e", 4, 6)]
        self.assertEqual(as_seen(rows, 2), EMPTY)
        self.assertEqual(as_seen(rows, 3), EMPTY | {"takes": {"t": 1}})
        base = EMPTY | {"takes": {"t": 1}, "releases": {"r": ["s", 3]}}
        self.assertEqual(as_seen(rows, 4), base)
        self.assertEqual(as_seen(rows, 5), base | {"through": {"s": 3}, "take_through": 1})
        self.assertEqual(as_seen(rows, 6), base | {"through": {"s": 3}, "take_through": 4})
        self.assertEqual(as_seen(rows, 7), base | {"through": {"s": 4}, "take_through": 4})

    def test_order_is_arrival_not_occurrence(self):
        rows = [event("take", "z", 9, 9), event("release", "z2", 8, 9),
                event("take", "a", 1, 10), event("release", "A2", 1, 12)]
        self.assertEqual(as_seen(rows, 10)["takes"], {"z": 9})
        self.assertEqual(as_seen(rows, 11)["takes"], {"a": 1, "z": 9})
        self.assertEqual(as_seen(rows, 12)["releases"], {"z2": ["s", 8]})
        self.assertEqual(as_seen(rows, 13)["releases"]["A2"], ["s", 1])

    def test_same_arrival_keeps_list_order_for_each_kind(self):
        for data, marker in (("release", "seal"), ("take", "close")):
            pair = [event(data, "z", 4, 8), event(marker, "a", 4, 8)]
            self.assertNotEqual(as_seen(pair, 9), EMPTY)
            for before in (0, 8, 9):
                with self.assertRaises(ValueError):
                    as_seen(pair[::-1], before)

    def test_marker_scope_is_not_global(self):
        rows = [event("seal", "A", 5, 6, "s"), event("release", "B", 0, 6, "S"),
                event("take", "C", 0, 6), event("close", "D", 6, 6),
                event("release", "E", 6, 7), event("seal", "F", 1, 8, "S")]
        self.assertEqual(as_seen(rows, 9), {"takes": {"C": 0}, "take_through": 6,
            "through": {"S": 1, "s": 5}, "releases": {"B": ["S", 0], "E": ["s", 6]}})

    def test_marker_can_trail_already_delivered_data(self):
        rows = [event("take", "t", 6, 6), event("release", "r", 5, 7),
                event("close", "c", 1, 8), event("seal", "k", 0, 8),
                event("take", "t2", 2, 9), event("release", "r2", 1, 10)]
        self.assertEqual(as_seen(rows, 11)["takes"], {"t": 6, "t2": 2})
        self.assertEqual(as_seen(rows, 11)["through"], {"s": 0})

    def test_each_marker_must_strictly_advance(self):
        for name in ("close", "seal"):
            first = event(name, "A", 2, 4)
            for t in (0, 1, 2):
                with self.assertRaises(ValueError):
                    as_seen([first, event(name, "B", t, 4)], 0)
            as_seen([first, event(name, "C", 3, 4)], 5)

    def test_late_backfill_after_inclusive_barrier(self):
        for marker, op in (("close", "take"), ("seal", "release")):
            for t in (0, 1, 2):
                rows = [event(marker, "m", 2, 3), event(op, "x", t, 100)]
                with self.assertRaises(ValueError):
                    as_seen(rows, 4)
            as_seen([event(marker, "m", 2, 3), event(op, "x", 3, 100)], 101)

    def test_no_implicit_registry_or_id_source_collision(self):
        rows = [event("take", "A"), event("release", "R", source="A"),
                event("seal", "S", source="new")]
        self.assertEqual(as_seen(rows, 1)["through"], {"new": 0})
        self.assertEqual(as_seen(rows, 1)["releases"], {"R": ["A", 0]})

    def test_duplicate_id_across_all_rows(self):
        for a in ("take", "close", "release", "seal"):
            for b in ("take", "close", "release", "seal"):
                with self.subTest(a=a, b=b), self.assertRaises(ValueError):
                    as_seen([event(a, "dup"), event(b, "dup", 1, 2, "Other")], 1)

    def test_unseen_suffix_is_checked(self):
        tail = event("take", "b", 2, 4)
        first = event("take", "a", 2, 3)
        for invalid in [tail | {"op": "open"}, tail | {"tick": 5}, tail | {"seen": 2},
                        tail | {"source": "s"}, tail | {"id": "a"}, tail | {"seen": True}]:
            with self.assertRaises(ValueError):
                as_seen([first, invalid], 0)

    def test_identifiers(self):
        good = ("0", "Z", "a.0_-", "T"+"-"*63)
        for v in good:
            as_seen([event("seal", v, source=v)], 0)
        for v in ("", "-", ".A", "_a", " A", "a b", "a/b", "A\n", "中", "Ａ",
                  "a\x00", "a\u200b", "a"*65, False, 1, [], {}, None):
            for key in ("id", "source"):
                with self.subTest(v=v, key=key), self.assertRaises(ValueError):
                    as_seen([event("release", "a") | {key: v}], 0)

    def test_shapes_and_op(self):
        for x in (None, 0, True, {}, "", (), iter([])):
            with self.assertRaises(ValueError):
                as_seen(x, 1)
        for x in (None, 0, True, [], {}, "close", ()):
            with self.assertRaises(ValueError):
                as_seen([x], 1)
        for op in (None, 2, [], {}, False, "Take", "release ", "close\n"):
            with self.assertRaises(ValueError):
                as_seen([event("take", "t") | {"op": op}], 1)
        for op in ("take", "release", "seal", "close"):
            item = event(op, "id")
            for key in item:
                with self.assertRaises(ValueError):
                    as_seen([{k: v for k, v in item.items() if k != key}], 1)
            for key in ("extra", 2, None):
                with self.assertRaises(ValueError):
                    as_seen([item | {key: 0}], 1)
        for op in ("take", "close"):
            with self.assertRaises(ValueError):
                as_seen([event(op, "t") | {"source": "s"}], 1)

    def test_integers_and_limit(self):
        for x in (True, False, 0.0, 2.0, "1", None, [], {}, -1, LIMIT+1):
            with self.assertRaises(ValueError):
                as_seen([], x)
            for key in ("tick", "seen"):
                with self.assertRaises(ValueError):
                    as_seen([event("release", "R", 0, LIMIT) | {key: x}], 1)
        with self.assertRaises(ValueError):
            as_seen([event("seal", "S", 2, 1)], 0)
        last = [event("take", "t", LIMIT-1, LIMIT-1), event("close", "c", LIMIT, LIMIT)]
        self.assertEqual(as_seen(last, LIMIT), EMPTY | {"takes": {"t": LIMIT-1}})

    def test_order_and_copy(self):
        rows = [event("release", "x.2", source="z"), event("release", "x.10", source="z"),
                event("take", "z"), event("take", "a"), event("seal", "b", source="A")]
        expected = None
        for order in permutations(rows):
            inputs = list(order)
            before = deepcopy(inputs)
            result = as_seen(inputs, 1)
            text = json.dumps(result)
            if expected is None:
                expected = text
            self.assertEqual(text, expected)
            self.assertEqual(list(result["takes"]), ["a", "z"])
            self.assertEqual(list(result["releases"]), ["x.10", "x.2"])
            result["releases"]["x.2"][0] = "changed"
            result["takes"].clear()
            self.assertEqual(result["releases"]["x.10"], ["z", 0])
            self.assertEqual(inputs, before)
            self.assertEqual(json.dumps(as_seen(inputs, 1)), expected)

    def test_large_history(self):
        rows = [event("take", str(i), i//2, i) for i in range(100000)]
        result = as_seen(rows, 50000)
        self.assertEqual(len(result["takes"]), 50000)
        self.assertEqual(result["takes"]["49999"], 24999)
        self.assertNotIn("50000", result["takes"])


if __name__ == "__main__":
    unittest.main()
