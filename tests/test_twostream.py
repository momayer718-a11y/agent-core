"""Contract tests for a strict prefix of two receipt streams."""

from copy import deepcopy
from itertools import permutations
import json
import unittest

from corework.twostream import as_seen


LIMIT = 2**63-1
EMPTY = {"base": {}, "trial": {}}


def receipt(arm="base", key="a", times=None, seen=5):
    return dict(arm=arm, id=key, times=[0, 2, 3] if times is None else times, seen=seen)


class Number(int):
    pass


class Text(str):
    pass


class Sequence(list):
    pass


class Object(dict):
    pass


class TwoStreamTests(unittest.TestCase):
    def test_empty_and_zero_cut(self):
        for before in (0, 1, LIMIT):
            self.assertEqual(as_seen([], before), EMPTY)
        self.assertEqual(as_seen([receipt()], 0), EMPTY)

    def test_delivered_in_only_one_arm(self):
        rows = [receipt("base", "j", [2, 3, 4], 4), receipt("trial", "j", [0, 0, 1], 7)]
        base = {"j": [2, 3, 4]}
        self.assertEqual(as_seen(rows, 4), EMPTY)
        for cut in (5, 6, 7):
            self.assertEqual(as_seen(rows, cut), {"base": base, "trial": {}})
        self.assertEqual(as_seen(rows, 8), {"base": base, "trial": {"j": [0, 0, 1]}})

    def test_done_is_not_arrival(self):
        rows = [receipt("trial", "late", [1, 1, 4], 4),
                receipt("base", "early", [0, 0, 1], 8)]
        self.assertEqual(as_seen(rows, 8), {"base": {}, "trial": {"late": [1, 1, 4]}})
        self.assertEqual(as_seen(rows, 9)["base"], {"early": [0, 0, 1]})

    def test_no_job_registry_workload_or_capacity_assumptions(self):
        rows = [receipt("trial", "x", [0, 0, 5]), receipt("base", "x", [1, 1, 2]),
                receipt("base", "z", [0, 0, 4]), receipt("base", "q", [1, 2, 3])]
        self.assertEqual(as_seen(rows, 6), {
            "base": {"q": [1, 2, 3], "x": [1, 1, 2], "z": [0, 0, 4]},
            "trial": {"x": [0, 0, 5]}})

    def test_ties_at_cut_and_id_order(self):
        data = [receipt("base", "z"), receipt("base", "A.2"), receipt("base", "A.10"),
                receipt("trial", "z"), receipt("trial", "1")]
        encodings = set()
        for order in permutations(data):
            rows = list(order)
            before = deepcopy(rows)
            self.assertEqual(as_seen(rows, 5), EMPTY)
            value = as_seen(rows, 6)
            self.assertEqual(list(value["base"]), ["A.10", "A.2", "z"])
            self.assertEqual(list(value["trial"]), ["1", "z"])
            encodings.add(json.dumps(value))
            self.assertEqual(rows, before)
        self.assertEqual(len(encodings), 1)

    def test_first_and_last_representable_times(self):
        rows = [receipt("base", "a", [0, 0, 1], 1),
                receipt("trial", "b", [0, LIMIT-2, LIMIT-1], LIMIT-1),
                receipt("base", "c", [LIMIT-1, LIMIT-1, LIMIT], LIMIT)]
        self.assertEqual(as_seen(rows, 1), EMPTY)
        self.assertEqual(as_seen(rows, LIMIT), {
            "base": {"a": [0, 0, 1]}, "trial": {"b": [0, LIMIT-2, LIMIT-1]}})

    def test_decreasing_receipts_across_arms(self):
        for arm in ("base", "trial"):
            with self.assertRaises(ValueError):
                as_seen([receipt(seen=6), receipt(arm, "b", seen=5)], 0)

    def test_no_duplicate_even_across_a_hidden_suffix(self):
        for arm in ("base", "trial"):
            other = "base" if arm == "trial" else "trial"
            for cut in (0, 6, 99):
                for tail in (receipt(arm), receipt(arm, times=[4, 4, 5], seen=8)):
                    with self.assertRaises(ValueError):
                        as_seen([receipt(arm), receipt(other), tail], cut)

    def test_validate_invisible_rows(self):
        first = receipt(seen=3)
        for row in (receipt("trial") | {"extra": 1}, receipt("trial") | {"seen": True},
                    receipt("trial", times=[2, 3, 3]), receipt("trial", key="bad/"),
                    receipt("Trial"), None):
            rows = [first, row]
            original = deepcopy(rows)
            with self.assertRaises(ValueError):
                as_seen(rows, 4)
            self.assertEqual(rows, original)

    def test_object_shapes(self):
        for wrong in (None, 0, True, "", {}, (), iter([]), Sequence()):
            with self.assertRaises(ValueError):
                as_seen(wrong, 3)
        for wrong in (None, 1, True, [], (), "base", Object(receipt())):
            with self.assertRaises(ValueError):
                as_seen([wrong], 3)
        for key in receipt():
            row = receipt()
            value = row.pop(key)
            with self.assertRaises(ValueError):
                as_seen([row], 3)
            row[Text(key)] = value
            with self.assertRaises(ValueError):
                as_seen([row], 3)
        for extra in ("x", None, 0, "job", "side"):
            with self.assertRaises(ValueError):
                as_seen([receipt() | {extra: 0}], 3)

    def test_arm_and_identifier(self):
        for a in ("", "BASE", " Trial", "trial\n", None, [], {}, 0, True, Text("base")):
            with self.assertRaises(ValueError):
                as_seen([receipt(a)], 1)
        for name in ("a", "A", "3", "z_6.-", "a"+"."*63):
            self.assertIn(name, as_seen([receipt(key=name)], 6)["base"])
        for name in ("", "_", ".", "-", "-a", "a ", "a\n", "\na", "Ａ", "甲",
                     "a\x00", "a/b", "a"*65, 0, False, {}, None, [], Text("a")):
            with self.assertRaises(ValueError):
                as_seen([receipt(key=name)], 1)

    def test_strict_array(self):
        for times in ([], [0, 0], [0, 0, 1, 2], "001", (0, 0, 1), {}, False,
                      Sequence([0, 0, 1]), iter([0, 0, 1]), 1, None):
            with self.assertRaises(ValueError):
                as_seen([receipt() | {"times": times}], 9)

    def test_temporal_inequalities(self):
        for times in ([2, 1, 3], [1, 1, 1], [0, 3, 2], [0, 1, 6], [4, 5, 0]):
            with self.assertRaises(ValueError):
                as_seen([receipt(times=times)], 0)
        self.assertEqual(as_seen([receipt(times=[0, 0, 5])], 6)["base"]["a"], [0, 0, 5])

    def test_exact_integers(self):
        values = (True, False, 1.0, None, "1", 1+0j, [], {}, -1, LIMIT+1, Number(1))
        for value in values:
            with self.subTest(value=value), self.assertRaises(ValueError):
                as_seen([], value)
            with self.assertRaises(ValueError):
                as_seen([receipt(seen=value)], 0)
            for position in range(3):
                triple = [0, 1, 2]
                triple[position] = value
                with self.assertRaises(ValueError):
                    as_seen([receipt(times=triple)], 0)
        for value in (True, Number(1), 1.0):
            with self.assertRaises(ValueError):
                as_seen([receipt(times=[0, 0, 1], seen=value)], 2)
            with self.assertRaises(ValueError):
                as_seen([receipt(times=[0, 0, value])], 2)

    def test_no_aliasing_or_mutation(self):
        shared = [0, 1, 2]
        rows = [receipt(key="z", times=shared), receipt("trial", "z", shared)]
        expected = deepcopy(rows)
        result = as_seen(rows, 8)
        result["base"]["z"][0] = 3
        self.assertEqual(result["trial"]["z"], shared)
        result["trial"].clear()
        self.assertEqual(rows, expected)
        self.assertEqual(as_seen(rows, 8), {"base": {"z": [0, 1, 2]}, "trial": {"z": [0, 1, 2]}})
        self.assertIsNot(as_seen([], 0)["base"], as_seen([], 0)["base"])

    def test_large_input_without_timeline_expansion(self):
        rows = [receipt(("base", "trial")[i % 2], str(i//2), [0, 0, 1], i+1)
                for i in range(100000)]
        result = as_seen(rows, 50002)
        self.assertEqual(len(result["base"]), 25001)
        self.assertEqual(len(result["trial"]), 25000)
        self.assertEqual(result["base"]["25000"], [0, 0, 1])
        self.assertNotIn("25000", result["trial"])


if __name__ == "__main__":
    unittest.main()
