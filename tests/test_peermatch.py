"""The comparison component is usable on its own."""

from copy import deepcopy
from itertools import product
import unittest

from corework.peermatch import compare

MAX = 2**63-1


class Integer(int):
    pass


class String(str):
    pass


class Array(list):
    pass


class Object(dict):
    pass


def peer(key, values):
    return {"id": key, "values": values}


def exhaustive():
    """Compare via sets of indexed cells. Include known absence and the largest integer."""
    n = 0
    for width in range(5):
        words = [list(t) for t in product([None, 0, 1, MAX], repeat=width)]
        rows = [peer(str(j), w) for j, w in enumerate(reversed(words))]
        indexed = [(r["id"], set(enumerate(r["values"]))) for r in rows]
        for target in words:
            wanted = set(enumerate(target))
            expect = [{"id": key, "different": sorted(i for i, _ in wanted-other)}
                      for key, other in indexed]
            answer = compare(target, rows)
            if answer != expect:
                raise AssertionError((target, answer, expect))
            n += len(rows)
    return n


class Tests(unittest.TestCase):
    def test_zero_width_and_no_peers(self):
        self.assertEqual(compare([], []), [])
        self.assertEqual(compare([None, MAX], []), [])
        self.assertEqual(compare([], [peer("z", []), peer("3", [])]),
                         [{"id": "z", "different": []}, {"id": "3", "different": []}])

    def test_order_every_difference_and_known_absence(self):
        target = [0, None, MAX, 8, 8, None, 5]
        rows = [peer("Z", [None, 0, MAX, 8, 3, None, 0]), peer("b-1", target[:]),
                peer("A.0", [MAX, None, 0, 6, 8, MAX, 2])]
        self.assertEqual(compare(target, rows), [
            {"id": "Z", "different": [0, 1, 4, 6]}, {"id": "b-1", "different": []},
            {"id": "A.0", "different": [0, 2, 3, 5, 6]}])

    def test_ids(self):
        good = ["0", "a", "A", "z9a-_.", "7"+"."*63]
        result = compare([], [peer(x, []) for x in good])
        self.assertEqual([r["id"] for r in result], good)
        for key in ("", "A"*65, "_name", ".dot", "-key", " a", "a ", "a\n", "a\r", "a/b",
                    "a\x00", "a中", "１２", "é", "aK", b"a", 1, True, None, (), [], {}, String("a")):
            with self.assertRaises(ValueError):
                compare([], [peer(key, [])])
        with self.assertRaises(ValueError):
            compare([0], [peer("x", [0]), peer("y", [0]), peer("x", [None])])

    def test_exact_shape_and_plain_keys(self):
        for bad in (None, {}, (), ["id", "values"], {"id": "t"}, {"values": []},
                    {"id": "t", "values": [], "more": 0}, {"id": "t", "value": []},
                    {String("id"): "t", "values": []}, {"id": "t", String("values"): []},
                    {1: "t", "values": []}, Object(peer("t", []))):
            with self.assertRaises(ValueError):
                compare([], [peer("p", []), bad])

    def test_lists_and_widths(self):
        for bad in (None, True, 0, "", {}, (), Array(), iter(()), b""):
            with self.assertRaises(ValueError):
                compare(bad, [])
            with self.assertRaises(ValueError):
                compare([], bad)
            with self.assertRaises(ValueError):
                compare([], [peer("x", bad)])
        for left, right in (([], [0]), ([0], []), ([1, 2], [1, 2, 3]), ([None, 0], [None])):
            with self.assertRaises(ValueError):
                compare(left, [peer("x", right)])

    def test_all_cells_validated(self):
        for bad in (True, False, -1, MAX+1, 2**180, 0.0, float("nan"), "0", b"", (), {}, [],
                    Integer(0), Integer(MAX), object()):
            for i in range(4):
                invalid = [0, 0, 0, 0]
                invalid[i] = bad
                with self.assertRaises(ValueError):
                    compare(invalid, [])
                with self.assertRaises(ValueError):
                    compare([0]*4, [peer("first", [0]*4), peer("last", invalid)])

    def test_isolation_and_late_errors(self):
        values = [1, None, 2]
        target = [0, None, 2]
        rows = [peer("one", values), peer("two", values), peer("three", target)]
        snapshot = deepcopy([target, rows])
        a = compare(target, rows)
        a[0]["different"].append(2)
        a[-1]["id"] = "changed"
        self.assertEqual(a[1]["different"], [0])
        self.assertEqual(compare(target, rows)[0]["different"], [0])
        self.assertEqual([target, rows], snapshot)
        rows.append(peer("wrong", [1, 2, True]))
        before = deepcopy(rows)
        with self.assertRaises(ValueError):
            compare(target, rows)
        self.assertEqual(rows, before)

    def test_wide_and_long(self):
        width = 100000
        self.assertEqual(compare([MAX]*width, [peer("p", [MAX]*(width-1)+[None])]),
                         [{"id": "p", "different": [width-1]}])
        n = 20000
        data = [peer(str(i), [i, None]) for i in range(n)]
        answer = compare([0, None], data)
        self.assertEqual(len(answer), n)
        self.assertEqual(answer[0], {"id": "0", "different": []})
        self.assertEqual(answer[-1], {"id": str(n-1), "different": [0]})

    def test_small_domain(self):
        self.assertEqual(exhaustive(), 69905)


if __name__ == "__main__":
    unittest.main()
