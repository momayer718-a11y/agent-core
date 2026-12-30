"""Standalone contract tests for pool. Run with python -B -m unittest."""

from copy import deepcopy
import unittest

from corework.casepool import pool


TOP = (1 << 63) - 1


def case(name="a", at=0, receipt=None):
    return {"id": name, "at": at, "receipt": receipt}


def groups(ready=(), pending=(), late=(), excluded=()):
    return dict(ready=list(ready), pending=list(pending),
                late=list(late), excluded=list(excluded))


class Text(str):
    pass


class Count(int):
    pass


class Array(list):
    pass


class Object(dict):
    pass


class CasePoolTests(unittest.TestCase):
    def rejected(self, rows, at=1, before=3):
        with self.assertRaises(ValueError):
            pool(rows, at=at, before=before)

    def test_empty_and_zero_bounds(self):
        self.assertEqual(pool([], 0, 0), groups())
        rows = [case("A", 0, [0, 0]), case("a", TOP)]
        self.assertEqual(pool(rows, 0, TOP), groups(excluded=["A", "a"]))
        self.assertEqual(pool(rows, 1, 0), groups(pending=["A"], excluded=["a"]))

    def test_crossed_boundaries_and_interleaved_order(self):
        rows = [case("z", 5, [5, 5]), case("p2", 0, [7, 8]),
                case("r2", 4, [5, 7]), case("l2", 0, [6, 7]),
                case("p1", 3), case("r1", 1, [1, 1]),
                case("l1", 2, [7, 7]), case("a", 6)]
        want = groups(["r2", "r1"], ["p2", "p1"], ["l2", "l1"], ["z", "a"])
        self.assertEqual(pool(rows, 5, 8), want)
        self.assertEqual(pool(rows[::-1], 5, 8),
                         {k: v[::-1] for k, v in want.items()})

    def test_receipt_at_cutoff_cannot_reveal_formation(self):
        rows = [case("h", 1, [4, 10]), case("i", 1, [7, 10]), case("j", 1)]
        self.assertEqual(pool(rows, 4, 10), groups(pending=["h", "i", "j"]))
        self.assertEqual(pool(rows, 4, 11), groups(["h"], ["j"], ["i"]))

    def test_before_may_precede_or_equal_decision(self):
        rows = [case("a", 0, [0, 1]), case("b", 1, [1, 2]),
                case("c", 3, [4, 4]), case("d", 4, [4, 4])]
        self.assertEqual(pool(rows, 4, 2), groups(["a"], ["b", "c"], (), ["d"]))
        self.assertEqual(pool(rows, 4, 4), groups(["a", "b"], ["c"], (), ["d"]))
        self.assertEqual(pool(rows, 4, 5), groups(["a", "b", "c"], (), (), ["d"]))

    def test_late_can_be_ready_for_a_different_decision(self):
        rows = [case("a", 3, [5, 5])]
        self.assertEqual(pool(rows, 3, 6), groups(excluded=["a"]))
        self.assertEqual(pool(rows, 4, 6), groups(late=["a"]))
        self.assertEqual(pool(rows, 5, 6), groups(["a"]))

    def test_maximum_receipt_can_never_clear_cutoff(self):
        rows = [case("r", TOP - 2, [TOP - 1, TOP - 1]),
                case("s", TOP - 1, [TOP, TOP]), case("t", TOP)]
        self.assertEqual(pool(rows, TOP, TOP), groups(["r"], ["s"], (), ["t"]))

    def test_ids_and_case_sensitivity(self):
        names = ["0", "A", "a", "1.-_", "Z" + "-" * 63]
        self.assertEqual(pool([case(k) for k in names], 2, 3), groups(pending=names))
        for key in ("", "0" * 65, "_", ".a", "-a", "a\n", "a b", "A/",
                    "Ａ", "2é", "\x00", None, 1, [], Text("a")):
            with self.subTest(key=key):
                self.rejected([case(key)])

    def test_duplicate_even_when_both_excluded(self):
        for at in (0, 1, 2):
            self.rejected([case("A", 1), case("A", 0, [0, 0])], at, 0)

    def test_validate_whole_table_before_filtering(self):
        rows = [case("ready", 0, [0, 0]), case("missing", 0)]
        for bad in (case("b", 1, [0, 3]), case("b", 2, [3, 2]),
                    case("b", 0, [True, 3]), case("b", 0, [1, TOP + 1]),
                    case("b", 2, [2]), {"id": "b", "at": 1},
                    case("missing", 2), {**case("x", 2), "extra": 1}):
            trial = rows + [bad]
            original = deepcopy(trial)
            self.rejected(trial)
            self.assertEqual(trial, original)

    def test_strict_ticks_everywhere(self):
        for bad in (-1, TOP + 1, 2 ** 130, Count(0), True, False, 0.0, "0",
                    None, [], {}, float("nan")):
            with self.subTest(tick=bad):
                self.rejected([], at=bad)
                self.rejected([], before=bad)
                self.rejected([case(at=bad)])
                self.rejected([case(receipt=[bad, TOP])])
                self.rejected([case(receipt=[0, bad])])

    def test_strict_container_types_and_keys(self):
        for rows in (None, False, (), {}, Array(), Array([case()]), [None],
                     [[]], [Object(case())], [{Text("id"): "a", "at": 0,
                                               "receipt": None}],
                     [{**case(), 1: 0}], [{"name": "a", "at": 0, "receipt": None}]):
            self.rejected(rows)

    def test_receipt_shape_and_causality(self):
        for pair in ([], [2], [2, 2, 2], (2, 2), Array([2, 2]), True,
                     [None, 2], [2, None], "22", {}, [1, 2], [3, 2]):
            self.rejected([case("d", 2, pair)], 3, 0)

    def test_shared_receipts_input_and_outputs_are_isolated(self):
        receipt = [0, 1]
        rows = [case("p", 0, receipt), case("q", 0, receipt)]
        before = deepcopy(rows)
        out = pool(rows=rows, at=2, before=3)
        self.assertIs(type(out), dict)
        self.assertTrue(all(type(k) is str and type(v) is list
                            for k, v in out.items()))
        self.assertEqual(len(set(map(id, out.values()))), 4)
        out["ready"].clear()
        out["late"].append("other")
        self.assertEqual(pool(rows, 2, 3), groups(["p", "q"]))
        self.assertEqual(rows, before)
        self.assertIs(rows[0]["receipt"], rows[1]["receipt"])

    def test_many_same_tick_cases_with_reverse_ids(self):
        names = [str(i) for i in reversed(range(1024))]
        rows = [case(k, 1, [1, 2]) for k in names]
        self.assertEqual(pool(rows, 2, 3), groups(names))


if __name__ == "__main__":
    unittest.main()
