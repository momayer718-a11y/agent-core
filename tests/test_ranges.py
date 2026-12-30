"""Standalone and package-level tests for strict, sparse position coverage."""

import json
import unittest
from copy import deepcopy
from itertools import permutations

from corework.ranges import gaps


LIMIT = (1 << 63) - 1


def row(source, position):
    return {"source": source, "position": position}


class GapTests(unittest.TestCase):
    def test_zero_empty_and_complete_sources_remain(self):
        self.assertEqual(gaps({"z": 0, "a": 1, "b": 5}, [row("a", 1)]),
                         {"a": [], "b": [[1, 5]], "z": []})
        self.assertEqual(gaps({"z": 0}, []), {"z": []})
        self.assertEqual(gaps({"z": 1}, []), {"z": [[1, 1]]})

    def test_maximal_inclusive_intervals(self):
        self.assertEqual(gaps({"A": 7}, [row("A", i) for i in (7, 1, 4, 6)]),
                         {"A": [[2, 3], [5, 5]]})
        self.assertEqual(gaps({"A": 10}, [row("A", i) for i in (4, 3, 8, 7)]),
                         {"A": [[1, 2], [5, 6], [9, 10]]})

    def test_sources_are_independent_and_sorted(self):
        totals = {"a.2": 2, "A": 1, "a.10": 2, "0": 0}
        result = gaps(totals, [row("a.2", 1), row("A", 1), row("a.10", 2)])
        self.assertEqual(list(result), ["0", "A", "a.10", "a.2"])
        self.assertEqual(result, {"0": [], "A": [], "a.10": [[1, 1]], "a.2": [[2, 2]]})

    def test_all_orders_and_replays(self):
        history = [row("a", 5), row("b", 2), row("a", 1), row("a", 2)]
        for order in permutations(history):
            self.assertEqual(gaps({"a": 5, "b": 3}, list(order)*3),
                             {"a": [[3, 4]], "b": [[1, 1], [3, 3]]})

    def test_late_position_splits_then_closes(self):
        totals = {"left": 5, "right": 2}
        seen = [row("right", 2), row("left", 1), row("left", 5)]
        self.assertEqual(gaps(totals, seen), {"left": [[2, 4]], "right": [[1, 1]]})
        seen.extend([row("left", 3)]*2)
        self.assertEqual(gaps(totals, seen), {"left": [[2, 2], [4, 4]], "right": [[1, 1]]})
        seen.extend([row("left", 4), row("right", 1), row("left", 2)])
        self.assertEqual(gaps(totals, seen), {"left": [], "right": []})

    def test_sparse_upper_bound(self):
        self.assertEqual(gaps({"S": LIMIT}, []), {"S": [[1, LIMIT]]})
        points = [LIMIT, LIMIT-1, 2**62, 1, 1, LIMIT]
        self.assertEqual(gaps({"S": LIMIT}, [row("S", i) for i in points]),
                         {"S": [[2, 2**62-1], [2**62+1, LIMIT-2]]})
        self.assertEqual(gaps({"S": LIMIT}, [row("S", LIMIT-1)]),
                         {"S": [[1, LIMIT-2], [LIMIT, LIMIT]]})

    def test_valid_ids(self):
        for source in ("A", "3", "x_.-", "B"+"-"*63, "x"*64):
            self.assertEqual(gaps({source: 1}, [row(source, 1)]), {source: []})

    def test_invalid_ids(self):
        for source in ("", ".x", "_A", "-1", "*", "a/b", "a b", "b\n", "a\u0000",
                       "a\u200b", "Ａ", "中", "X"*65, 1, False, None):
            with self.subTest(source=source):
                with self.assertRaises(ValueError):
                    gaps({source: 0}, [])
                with self.assertRaises(ValueError):
                    gaps({"A": 1}, [row(source, 1)])
        for value in ([], {}):
            with self.assertRaises(ValueError):
                gaps({"A": 1}, [row(value, 1)])

    def test_bad_totals(self):
        for bad in (None, {}, [], 1, "", True, (("A", 1),)):
            with self.assertRaises(ValueError):
                gaps(bad, [])
        for bad in (True, False, -1, LIMIT+1, 1.0, None, [], {}, "1"):
            with self.assertRaises(ValueError):
                gaps({"A": 1, "B": bad}, [row("A", 1)])

    def test_bad_positions(self):
        for value in (False, True, -1, 0, 3, LIMIT+1, 1.0, "1", None, [], {}):
            with self.assertRaises(ValueError):
                gaps({"A": 2}, [row("A", value)])
        with self.assertRaises(ValueError):
            gaps({"A": 0}, [row("A", 1)])
        with self.assertRaises(ValueError):
            gaps({"A": LIMIT}, [row("A", LIMIT+1)])

    def test_bad_container_or_row(self):
        for bad in (None, {}, True, "x", (row("A", 1),), iter([])):
            with self.assertRaises(ValueError):
                gaps({"A": 1}, bad)
        for bad in (None, 0, True, "A", [], ["A", 1], {}, {"source": "A"},
                    {"position": 1}, {"Source": "A", "position": 1},
                    row("A", 1) | {"extra": 0}):
            with self.assertRaises(ValueError):
                gaps({"A": 1}, [row("A", 1), bad])

    def test_unplanned_and_out_of_source_bounds(self):
        for bad in (row("B", 1), row("a", 1), row("A", 2)):
            with self.assertRaises(ValueError):
                gaps({"A": 1, "b": 3}, [row("A", 1), row("A", 1), bad])

    def test_json_and_no_aliasing(self):
        totals = {"Z": 0, "D": 4, "A": 4}
        observed = [row("D", 2), row("A", 2), row("D", 2)]
        before = json.dumps([totals, observed])
        result = gaps(totals, observed)
        self.assertEqual(json.loads(json.dumps(result)), result)
        self.assertIs(type(result["A"]), list)
        self.assertIs(type(result["A"][0]), list)
        self.assertIs(type(result["A"][0][0]), int)
        result["A"][0][0] = 0
        self.assertEqual(result["D"], [[1, 1], [3, 4]])
        self.assertEqual(gaps(totals, observed)["A"], [[1, 1], [3, 4]])
        self.assertEqual(before, json.dumps([totals, observed]))

    def test_invalid_tail_does_not_change_inputs(self):
        totals = {"Z": 4}
        observed = [row("Z", 4), row("Z", 1), row("Z", False)]
        copy = deepcopy((totals, observed))
        with self.assertRaises(ValueError):
            gaps(totals, observed)
        self.assertEqual(copy, (totals, observed))

    def test_many_unique_positions_and_duplicates(self):
        observed = [row("S", i) for i in range(100000, 0, -1)]
        self.assertEqual(gaps({"S": LIMIT}, observed + observed[::-1]),
                         {"S": [[100001, LIMIT]]})


if __name__ == "__main__":
    unittest.main()
