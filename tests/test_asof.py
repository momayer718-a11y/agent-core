"""Point-in-time contract, including conflicts, replays and invisible bad rows."""

import json
from copy import deepcopy
from itertools import permutations
import unittest

from corework.asof import snapshot


def row(tick=0, seen=0, value=1, source="A"):
    return {"source": source, "tick": tick, "seen": seen, "value": value}


class SnapshotTests(unittest.TestCase):
    def test_empty_and_zero(self):
        self.assertEqual(snapshot([], 0), {})
        self.assertEqual(snapshot([], 1), {})
        self.assertEqual(snapshot([row()], 0), {})
        self.assertEqual(snapshot([row()], 1), {"A": row()})

    def test_strictly_before(self):
        early = row(1, 2, -8)
        boundary = row(5, 9, 8)
        self.assertEqual(snapshot([boundary, early], 2), {})
        self.assertEqual(snapshot([boundary, early], 9), {"A": early})
        self.assertEqual(snapshot([boundary, early], 10), {"A": boundary})

    def test_late_older_row_does_not_roll_back(self):
        cells = [row(1, 22, 7), row(5, 5, 0), row(4, 10, 10), row(9, 24, -1)]
        for perm in permutations(cells):
            self.assertEqual(snapshot(list(perm), 23), {"A": row(5, 5, 0)})
            self.assertEqual(snapshot(list(perm), 25), {"A": row(9, 24, -1)})

    def test_tie_keeps_earliest_seen(self):
        same = [row(1, k, -2) for k in (5, 6, 2, 6)]
        for order in permutations(same):
            self.assertEqual(snapshot(list(order), 7), {"A": row(1, 2, -2)})

    def test_latest_conflict_and_same_value_replay(self):
        for order in permutations([row(), row(0, 1, 2), row(0, 2, 1), row(0, 1, 1)]):
            items = list(order)
            self.assertEqual(snapshot(items, 1), {"A": row()})
            with self.assertRaises(ValueError):
                snapshot(items, 3)

    def test_conflict_appears_then_is_superseded(self):
        old, conflict, newer = row(), row(0, 2, -1), row(1, 4, 0)
        for order in permutations([old, conflict, newer, row(0, 6, 22)]):
            items = list(order)
            self.assertEqual(snapshot(items, 2), {"A": old})
            for cutoff in (3, 4):
                with self.assertRaises(ValueError):
                    snapshot(items, cutoff)
            self.assertEqual(snapshot(items, 5), {"A": newer})
            self.assertEqual(snapshot(items, 7), {"A": newer})

    def test_conflict_is_per_source(self):
        for order in permutations([row(), row(value=-1), row(3, 3, 0, "B")]):
            with self.assertRaises(ValueError):
                snapshot(list(order), 4)
        conflict = [row(), row(value=-1), row(3, 3, 2, "A"),
                    row(source="B"), row(value=-1, source="B")]
        with self.assertRaises(ValueError):
            snapshot(conflict, 4)

    def test_sorted_and_complete_rows(self):
        ids = ["z", "0", "ABC", "A.2", "A.10", "7_.-", "a", "a"+"_"*63]
        records = [row(0, 1, i, name) for i, name in enumerate(ids)]
        result = snapshot(records+[row(2, 3, 9, "Q")], 3)
        self.assertEqual(list(result), sorted(ids))
        self.assertEqual(result, {r["source"]: r for r in records})
        self.assertEqual(json.loads(json.dumps(result)), result)

    def test_integer_range_is_not_truncated(self):
        n = 1 << 300
        current = row(n, n+1, -n)
        self.assertEqual(snapshot([current], n+1), {})
        self.assertEqual(snapshot([current], n+2), {"A": current})

    def test_no_mutation_or_row_aliasing(self):
        events = [row(1, 6, -3), row(1, 4, -3), row(1, 1, 0, "B")]
        saved = deepcopy(events)
        got = snapshot(events, 8)
        got["A"]["value"] = 88
        got["B"].clear()
        self.assertEqual(events, saved)
        self.assertEqual(snapshot(events, 8), {"A": saved[1], "B": saved[2]})
        invalid = events+[row(1, 2, 9)]
        before = deepcopy(invalid)
        with self.assertRaises(ValueError):
            snapshot(invalid, 8)
        self.assertEqual(invalid, before)

    def test_bad_source(self):
        for source in ("", "-A", ".A", "_A", " A", "A\n", "a/b", "a b", "Ｂ", "中",
                       "A\u0000", "A\u200b", "A"*65, None, True, 1, [], {}):
            with self.subTest(source=source), self.assertRaises(ValueError):
                snapshot([row(source=source)], 0)

    def test_bad_cutoff_and_list(self):
        for cutoff in (-1, False, True, 0.0, "2", None, [], {}):
            with self.subTest(cutoff=cutoff), self.assertRaises(ValueError):
                snapshot([], cutoff)
        for records in ((), (row(),), iter([]), {}, 0, None, "", False):
            with self.assertRaises(ValueError):
                snapshot(records, 2)

    def test_field_shapes_even_when_unseen(self):
        for key in row():
            bad = row()
            del bad[key]
            with self.assertRaises(ValueError):
                snapshot([bad], 0)
        for bad in (True, 0, "", None, [], {}, row() | {"extra": 1},
                    {"source": "A", "tick": 1, "seen": 1, 3: 0}):
            with self.assertRaises(ValueError):
                snapshot([row(), bad], 0)

    def test_bad_integers_even_when_unseen(self):
        for key in ("tick", "seen", "value"):
            for item in (True, False, 1.0, "1", None, [], {}):
                with self.subTest(key=key, item=item), self.assertRaises(ValueError):
                    snapshot([row(), row(4, 5, 1) | {key: item}], 1)
        for bad in (row(-1, 1), row(2, 1), row(1, -1)):
            with self.assertRaises(ValueError):
                snapshot([bad], 0)

    def test_ignored_values_still_require_structure(self):
        with self.assertRaises(ValueError):
            snapshot([row(5, 5), row(2, 4, False)], 6)
        with self.assertRaises(ValueError):
            snapshot([row(5, 5), row(2, 99, -1) | {"note": None}], 6)

    def test_large_reverse_delivery(self):
        events = [row(i, 200000-i, -i) for i in range(100000)]
        result = snapshot(events, 200001)
        self.assertEqual(result, {"A": row(99999, 100001, -99999)})
        self.assertEqual(snapshot(list(reversed(events)), 100001), {})


if __name__ == "__main__":
    unittest.main()
