"""Independent tests of the public compare function."""

from copy import deepcopy
from itertools import product
import unittest

from waitmatch import compare


MAX = 2**63 - 1


def action(name, data):
    return {"id": name, "inputs": data}


class Text(str):
    pass


class Number(int):
    pass


class Rows(list):
    pass


class Fields(dict):
    pass


def exhaustive():
    names = ("x-", "X", "x", "9.z")
    cells = (None, 0, 1, MAX)
    maps = [{k: v for k, v in zip(names, vals) if v is not None}
            for vals in product(cells, repeat=len(names))]
    rows = [action(str(i), d) for i, d in enumerate(reversed(maps))]
    pairs = 0
    coded = [(row["id"], set(row["inputs"].items())) for row in rows]
    for target in maps:
        base = set(target.items())
        expected = [{"id": name, "different": sorted({k for k, v in base ^ values})}
                    for name, values in coded]
        if compare(target, rows) != expected:
            raise AssertionError(target)
        pairs += len(rows)
    return pairs


class Tests(unittest.TestCase):
    def test_empty_and_same(self):
        self.assertEqual(compare({}, []), [])
        self.assertEqual(compare({"0": MAX}, []), [])
        self.assertEqual(compare({}, [action("A", {}), action("B", {"a": 0})]),
                         [{"id": "A", "different": []}, {"id": "B", "different": ["a"]}])
        self.assertEqual(compare({"x": 0, "b": MAX}, [action("x", {"b": MAX, "x": 0})]),
                         [{"id": "x", "different": []}])

    def test_field_order_and_action_order(self):
        target = {"b": 0, "a_": 9, "a": 5, "a.": 4, "a0": 7, "a-": 1, "Y": MAX}
        rows = [action("z", {"b": 0, "a0": 0, "Y": 0, "aA": 4, "4": 0}),
                action("a", target), action("0", {"b": 1, "a.": 4, "A": 0})]
        self.assertEqual(compare(target, rows), [
            {"id": "z", "different": ["4", "Y", "a", "a-", "a.", "a0", "aA", "a_"]},
            {"id": "a", "different": []},
            {"id": "0", "different": ["A", "Y", "a", "a-", "a0", "a_", "b"]}])

    def test_presence_is_distinct_from_zero(self):
        self.assertEqual(compare({"x": 0, "y": 9}, [action("x", {"z": 0, "y": 8})]),
                         [{"id": "x", "different": ["x", "y", "z"]}])
        self.assertEqual(compare({"t": MAX}, [action("a", {"t": MAX-1})]),
                         [{"id": "a", "different": ["t"]}])

    def test_ids_in_both_namespaces(self):
        good = ["a", "A", "0", "A_.9-", "5"+"-"*63]
        shared = {k: 0 for k in good}
        self.assertEqual(compare(shared, [action(k, shared) for k in good]),
                         [{"id": k, "different": []} for k in good])
        for key in ("", "A"*65, "_a", "-a", ".a", "a!", "a/b", " x", "x ", "a\n",
                    "a\r", "a\x00", "纸", "Ａ", "aK", "8²", Text("A"), None, 0, True, (), b"ok"):
            with self.assertRaises(ValueError):
                compare({key: 0}, [])
            with self.assertRaises(ValueError):
                compare({}, [action("first", {}), action("ok", {key: 8})])
            with self.assertRaises(ValueError):
                compare({}, [action(key, {})])
        for key in ([], {}, set()):
            with self.assertRaises(ValueError):
                compare({}, [action(key, {})])
        with self.assertRaises(ValueError):
            compare({}, [action("x", {}), action("X", {}), action("x", {"f": 1})])

    def test_only_plain_containers(self):
        for bad in (None, (), 2, True, b"", "", iter(()), [], Rows(), Fields()):
            with self.assertRaises(ValueError):
                compare(bad, [])
            with self.assertRaises(ValueError):
                compare({}, [action("x", {}), action("y", bad)])
        for bad in (None, {}, (), set(), "", True, 2, iter(()), Rows()):
            with self.assertRaises(ValueError):
                compare({}, bad)

    def test_exact_rows_and_keys(self):
        for bad in (None, [], ["id", "inputs"], {"id": "a"}, {"inputs": {}},
                    {"id": "a", "input": {}}, {"id": "a", "inputs": {}, "z": 1},
                    {Text("id"): "a", "inputs": {}}, {"id": "a", Text("inputs"): {}},
                    {0: "a", "inputs": {}}, Fields(action("a", {}))):
            with self.assertRaises(ValueError):
                compare({}, [action("first", {}), bad])

    def test_values_and_late_errors(self):
        for v in (False, True, None, -1, MAX+1, 2**180, 1.0, float("nan"), b"3", "4", [], {},
                  (), object(), Number(0), Number(MAX)):
            with self.assertRaises(ValueError):
                compare({"a": 0, "b": v}, [])
            with self.assertRaises(ValueError):
                compare({"b": 1}, [action("0", {}), action("1", {"b": v})])
            with self.assertRaises(ValueError):
                compare({}, [action("extra", {"Z": v})])

    def test_no_aliases_or_mutation(self):
        target = {"Z": 2, "0": 9}
        other = {"Z": 1, "0": 9}
        rows = [action("0", target), action("1", other), action("2", other)]
        original = deepcopy((target, rows))
        actual = compare(target, rows)
        actual[0]["different"].append("a")
        actual[1]["different"].clear()
        actual[1]["id"] = "bad"
        self.assertEqual(actual[2]["different"], ["Z"])
        self.assertEqual(compare(target, rows)[0]["different"], [])
        self.assertEqual((target, rows), original)
        rows.append(action("3", {"f": True}))
        snapshot = deepcopy(rows)
        with self.assertRaises(ValueError):
            compare(target, rows)
        self.assertEqual(rows, snapshot)

    def test_scaling(self):
        fields = {str(i): i for i in range(50000)}
        changed = fields.copy()
        changed.pop("0")
        changed["50000"] = 0
        self.assertEqual(compare(fields, [action("x", changed)]),
                         [{"id": "x", "different": ["0", "50000"]}])
        rows = [action(str(i), {"v": i}) for i in range(20000)]
        result = compare({"v": 0}, rows)
        self.assertEqual(len(result), 20000)
        self.assertEqual(result[0], {"id": "0", "different": []})
        self.assertEqual(result[-1], {"id": "19999", "different": ["v"]})

    def test_all_small_dictionaries(self):
        self.assertEqual(exhaustive(), 65536)


if __name__ == "__main__":
    unittest.main()
