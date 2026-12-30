"""Contract tests for the standalone local-signal audit."""

import copy
import json
import unittest

from corework.viewgroups import groups


MAX = (1 << 63) - 1


class IntLike(int):
    pass


class ListLike(list):
    pass


class DictLike(dict):
    pass


class StrLike(str):
    pass


def entry(name, action=0, signal=None):
    return {"id": name, "signal": [] if signal is None else signal, "action": action}


def verdict(n, repeated=0, conflicts=0, minimum=0, first=None):
    return dict(groups=n, repeated=repeated, conflicts=conflicts,
                minimum=minimum, first=first)


class TestViewGroups(unittest.TestCase):
    def reject(self, value):
        with self.assertRaises(ValueError):
            groups(value)

    def test_empty(self):
        result = groups([])
        self.assertEqual(result, verdict(0))
        for field in ("groups", "repeated", "conflicts", "minimum"):
            self.assertIs(type(result[field]), int)
        self.assertIsNone(result["first"])

    def test_single_and_agreement(self):
        rows = [entry(s, 41) for s in "zZ0"]
        self.assertEqual(groups(rows[:1]), verdict(1))
        self.assertEqual(groups(rows), verdict(1, 1))

    def test_scan_order_and_group_head(self):
        rows = [entry("x", 0), entry("z", 2, [[]]), entry("b", 2, [[]]),
                entry("c", 5, [[]]), entry("a", 1), entry("d", 6, [[]])]
        self.assertEqual(groups(rows), verdict(2, 2, 2, 3, ["z", "c"]))
        self.assertEqual(groups(rows[::-1]), verdict(2, 2, 2, 3, ["d", "c"]))

    def test_mode_is_not_head(self):
        rows = [entry(str(i), n) for i, n in enumerate([1, 5, 5, 3, 5, 3])]
        self.assertEqual(groups(rows), verdict(1, 1, 1, 3, ["0", "1"]))

    def test_tied_modes_multiple_durations(self):
        rows = [entry(str(i), n) for i, n in enumerate([2, 2, MAX, 1, MAX, 1])]
        self.assertEqual(groups(rows), verdict(1, 1, 1, 4, ["0", "2"]))

    def test_shape_row_order_and_missing_values(self):
        tables = [[], [[]], [[], []], [[None]], [[0]], [[0, None]], [[None, 0]],
                  [[0], [None]], [[0], [], [None]], [[], [0], [None]],
                  [[0], [None], []], [[0, None], []], [[0, None], [1]]]
        rows = [entry(str(i), i, tbl) for i, tbl in enumerate(tables)]
        self.assertEqual(groups(rows), verdict(len(rows)))
        rows.append(entry("match", 7, [[0], [None]]))
        self.assertEqual(groups(rows), verdict(len(tables), 1))

    def test_large_values_and_hash_collisions(self):
        # Some interpreters give these distinct integers identical hashes.
        values = [0, 2**61-1, 2**62-2, MAX-1, MAX]
        rows = [entry(str(n), n, [[n]]) for n in values]
        rows.extend(entry("x"+str(n), n, [[MAX]]) for n in values)
        self.assertEqual(groups(rows), verdict(5, 1, 1, 4, [str(MAX), "x0"]))

    def test_unbounded_shape(self):
        table = [[] for _ in range(2048)] + [[None, MAX] * 2048]
        self.assertEqual(groups([entry("A", 4, table), entry("a", 1, table)]),
                         verdict(1, 1, 1, 1, ["A", "a"]))

    def test_aliases_and_detached_output(self):
        line = [MAX, None]
        table = [line, line, []]
        rows = [entry("Z", 9, table), entry("V", 3, table)]
        before = copy.deepcopy(rows)
        result = groups(rows)
        result["first"].clear()
        result["minimum"] = 0
        self.assertEqual(groups(rows), verdict(1, 1, 1, 1, ["Z", "V"]))
        self.assertEqual(rows, before)
        self.assertIs(rows[1]["signal"], table)
        self.assertIs(table[1], line)
        self.assertEqual(groups(rows), groups(json.loads(json.dumps(rows))))

    def test_dictionary_key_order(self):
        rows = [dict(signal=[], action=2, id="K"), entry("k", 2)]
        self.assertEqual(groups(rows), verdict(1, 1))

    def test_identifier_edges(self):
        rows = [entry(s) for s in ["0", "0._-", "x"*64, "A", "a", "z."]]
        self.assertEqual(groups(rows), verdict(1, 1))
        for bad in ["", "_a", ".a", "-a", "a"*65, "a\n", "a b", "a/0",
                    "a\x00", "Ⅳ", "０", "aß", "中", StrLike("abc"), None,
                    True, 0, [], b"A"]:
            with self.subTest(value=bad):
                self.reject([entry(bad)])

    def test_duplicate_across_groups(self):
        self.reject([entry("a"), entry("x", 1), entry("a", 2, [[3]])])

    def test_outer_sequence(self):
        for bad in (None, 0, "", {}, (), iter([]), ListLike()):
            self.reject(bad)

    def test_bad_row_type(self):
        for bad in (None, 1, False, [], (), "id", DictLike(entry("i"))):
            self.reject([bad])

    def test_missing_extra_or_nonstandard_keys(self):
        row = entry("R")
        for key in row:
            self.reject([{k: v for k, v in row.items() if k != key}])
            self.reject([{StrLike(k) if k == key else k: v for k, v in row.items()}])
        self.reject([dict(row, extra=0)])
        self.reject([{0: None, "signal": [], "action": 0}])

    def test_signal_depth(self):
        for bad in (None, (), {}, 1, "", ListLike([]), [None], [1], ["0"],
                    [()], [{}], [ListLike()], [[[1]]], [[[]]]):
            self.reject([dict(entry("x"), signal=bad)])

    def test_tick_type_and_bounds(self):
        for bad in (-1, MAX+1, 1 << 200, 0.0, float("nan"), False, True, IntLike(0),
                    "2", [], {}, (), b"1"):
            self.reject([entry("x", bad)])
            self.reject([entry("x", 1, [[], [1, None, bad]])])
        self.reject([entry("x", None)])

    def test_validate_after_first_conflict(self):
        rows = [entry("x"), entry("y", 1)]
        for bad in (entry("y"), entry("z", 0, [[], [False]]), entry("z", -1), {}):
            self.reject(rows + [bad])

    def test_recursive_list_is_not_a_signal(self):
        loop = []
        loop.append(loop)
        self.reject([entry("x", 0, loop)])


if __name__ == "__main__":
    unittest.main()
