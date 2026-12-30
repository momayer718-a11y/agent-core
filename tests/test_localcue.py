"""Unit and invariance checks for project."""

from copy import deepcopy
import json
import unittest

from corework.localcue import project


MAX = (1 << 63) - 1


class Number(int):
    pass


class Columns(list):
    pass


class LocalCueTests(unittest.TestCase):
    def check(self, cells, at, before, values, missing, late):
        original = deepcopy(cells)
        result = project(cells, at, before)
        self.assertEqual(cells, original)
        self.assertEqual(result, dict(values=values, missing=missing, late=late))
        self.assertIs(type(result), dict)
        self.assertEqual(json.loads(json.dumps(result)), result)
        self.assertEqual(len({id(part) for part in result.values()}), 3)
        for key, part in result.items():
            self.assertIs(type(key), str)
            self.assertIs(type(part), list)
            self.assertIsNot(part, cells)
            for value in part:
                if value is not None:
                    self.assertIs(type(value), int)
        return result

    def invalid(self, cells, at=3, before=0):
        original = deepcopy(cells)
        with self.assertRaises(ValueError):
            project(cells, at, before)
        self.assertEqual(cells, original)

    def test_empty_and_all_gaps(self):
        self.check([], 0, 0, [], [], [])
        self.check([None] * 5, 3, 5, [None] * 5, list(range(5)), [])

    def test_cutoff_exclusive_decision_inclusive(self):
        cells = [[0, 2, 2], [4, 2, 3], [1, 3, 3]]
        self.check(cells, 2, 2, [None] * 3, [0, 1, 2], [])
        self.check(cells, 2, 3, [0, None, None], [1, 2], [])
        self.check(cells, 2, 4, [0, 4, None], [], [2])
        self.check(cells, 3, 4, [0, 4, 1], [], [])

    def test_before_can_precede_decision(self):
        cells = [[3, 1, 1], [2, 3, 4], [5, 7, 7]]
        self.check(cells, 6, 4, [3, None, None], [1, 2], [])
        self.check(cells, 6, 6, [3, 2, None], [2], [])

    def test_late_requires_audit_evidence(self):
        cells = [[25, 11, 18], [32, 12, 19], [77, 10, 19], None]
        self.check(cells, 10, 18, [None] * 4, list(range(4)), [])
        self.check(cells, 10, 19, [None] * 4, [1, 2, 3], [0])
        self.check(cells, 10, 20, [None, None, 77, None], [3], [0, 1])

    def test_arbitrary_order_duplicates_and_zero(self):
        cells = [[8, 7, 7], None, [0, 0, 8], [8, 7, 7], [4, 1, 2],
                 [1, 3, 9], [0, 0, 0], [5, 4, 5], None]
        self.check(cells, 3, 8, [None, None, None, None, 4, None, 0, None, None],
                   [1, 2, 5, 8], [0, 3, 7])

    def test_missing_cells_can_be_replaced_without_leaking(self):
        a = [None, [2, 0, 7], [8, 6, 8], [4, 3, 4]]
        b = [[MAX, 0, MAX], [0, MAX, MAX], None, [4, 3, 4]]
        self.assertEqual(project(a, 3, 7), project(b, 3, 7))
        self.assertNotEqual(project(a, 3, 8), project(b, 3, 8))

    def test_late_hides_value_and_knowledge_time(self):
        a = [[12, 3, 6]]
        b = [[0, 5, 5]]
        self.assertEqual(project(a, 2, 7), project(b, 2, 7))
        self.assertNotEqual(project(a, 3, 7), project(b, 3, 7))

    def test_upper_bound_arrival_never_inside_cutoff(self):
        cells = [[MAX, 0, 0], [MAX, MAX, MAX], [0, MAX - 1, MAX - 1], [2, 0, MAX]]
        self.check(cells, MAX - 2, MAX, [MAX, None, None, None], [1, 3], [2])
        self.check(cells, MAX, MAX, [MAX, None, 0, None], [1, 3], [])

    def test_shifting_both_clocks_preserves_values(self):
        cells = [None, [0, 0, 1], [MAX, 2, 3], [5, 4, 4], [7, 2, 5]]
        offset = MAX - 6
        shifted = [None if c is None else [c[0], c[1]+offset, c[2]+offset] for c in cells]
        for t in range(7):
            for b in range(7):
                self.assertEqual(project(shifted, t+offset, b+offset), project(cells, t, b))

    def test_outputs_are_independent(self):
        cell = [1, 0, 0]
        cells = [cell, cell, [2, 3, 3], None]
        a = project(cells, 0, 4)
        b = project(cells, 0, 4)
        for part in a.values():
            part.clear()
        self.assertEqual(cells, [[1, 0, 0], [1, 0, 0], [2, 3, 3], None])
        self.assertEqual(b, dict(values=[1, 1, None, None], missing=[3], late=[2]))
        self.assertEqual(b, project(cells, 0, 4))

    def test_decision_and_cutoff_types_even_without_cells(self):
        for bad in (True, False, 1.0, None, "2", -1, MAX + 1, [], {}, Number(1)):
            self.invalid([], bad, 4)
            self.invalid([], 0, bad)

    def test_outer_shape(self):
        for bad in (None, True, 0, 1.0, "x", (), {}, Columns(), Columns([None])):
            self.invalid(bad)

    def test_cell_shape(self):
        for bad in (True, 0, 0.0, "123", {}, (), (1, 2, 3), [1], [], [1, 2],
                    [1, 2, 3, 4], Columns([1, 2, 3])):
            self.invalid([None, bad])

    def test_numeric_fields_and_invalid_hidden_suffix(self):
        for j in range(3):
            for bad in (True, False, 1.0, "1", None, -1, MAX + 1, [], {}, Number(1)):
                column = [1, 1, 1]
                column[j] = bad
                self.invalid([[1, 0, 0], None, column], 0, 0)
                self.invalid([column], 1, 2)

    def test_invalid_chronology_even_when_only_missing_would_show(self):
        for at, before in ((0, 0), (1, 1), (2, 3), (MAX, MAX)):
            self.invalid([None, [0, 0, 0], [7, 2, 1]], at, before)
            self.invalid([[MAX, MAX, MAX - 1]], at, before)


if __name__ == "__main__":
    unittest.main()
