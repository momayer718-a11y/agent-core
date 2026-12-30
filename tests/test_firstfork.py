"""Contract tests for the two distinct meanings of None."""

from copy import deepcopy
import unittest

from corework.firstfork import diff, locate


TOP = 2**63 - 1


class Number(int):
    pass


class Sequence(list):
    pass


class Similar:
    def __eq__(self, other):
        raise AssertionError("unexpected equality comparison")

    def __bool__(self):
        raise AssertionError("unexpected truth test")


class LocateTests(unittest.TestCase):
    def test_empty_or_all_equal(self):
        for row in ([], [True], [True]*10):
            self.assertEqual(locate(row), dict(first=None, gap=None, state="same"))

    def test_gap_before_difference(self):
        self.assertEqual(locate([True, None, None, False, False]),
                         dict(first=3, gap=1, state="unknown"))
        self.assertEqual(locate([None, False]), dict(first=1, gap=0, state="unknown"))

    def test_gap_after_difference(self):
        self.assertEqual(locate([False, None, False]), dict(first=0, gap=1, state="different"))
        self.assertEqual(locate([True, False, True]), dict(first=1, gap=None, state="different"))

    def test_missing_without_disagreement(self):
        self.assertEqual(locate([None]), dict(first=None, gap=0, state="unknown"))
        self.assertEqual(locate([True, True, None]), dict(first=None, gap=2, state="unknown"))

    def test_evidence_arrives_in_either_direction(self):
        xs = [None, True, False]
        prior = locate(xs)
        self.assertEqual(xs, [None, True, False])
        xs[0] = True
        self.assertEqual(locate(xs), dict(first=2, gap=None, state="different"))
        xs[0] = False
        self.assertEqual(locate(xs), dict(first=0, gap=None, state="different"))
        self.assertEqual(prior, dict(first=2, gap=0, state="unknown"))

    def test_bad_input(self):
        for obj in (None, {}, "True", (True,), iter(()), Sequence([True])):
            self.assertRaises(ValueError, locate, obj)

    def test_strict_bool_including_suffix(self):
        for obj in (0, 1, 1.0, Number(0), "True", [], {}, Similar()):
            self.assertRaises(ValueError, locate, [obj])
            self.assertRaises(ValueError, locate, [False, None, obj])

    def test_long_input(self):
        self.assertEqual(locate([True]*100000 + [False, None]),
                         dict(first=100000, gap=100001, state="different"))


class DiffTests(unittest.TestCase):
    def test_empty_and_uneven(self):
        for row in ([], [[]], [[], [0, None, TOP], [], [3]]):
            self.assertIsNone(diff(row, deepcopy(row)))

    def test_none_compares_as_a_value(self):
        self.assertEqual(diff([[None, None]], [[None, 0]]), [0, 1])
        self.assertEqual(diff([[], [TOP]], [[], [None]]), [1, 0])

    def test_row_then_column_and_symmetry(self):
        left = [[], [0, 0, 1, 3], [9]]
        right = [[], [0, 0, 2, 0], [0]]
        old = deepcopy((left, right))
        answer = diff(left, right)
        self.assertEqual(answer, [1, 2])
        answer[0] = 8
        self.assertEqual(diff(right, left), [1, 2])
        self.assertEqual(diff(left, right), [1, 2])
        self.assertEqual((left, right), old)

    def test_different_shapes(self):
        for left, right in (([], [[]]), ([[0]], [[0], []]), ([[0], []], [[], [0]]),
                            ([[1], [0]], [[2], []]), ([[1], []], [[2], [3]])):
            self.assertRaises(ValueError, diff, left, right)
            self.assertRaises(ValueError, diff, right, left)

    def test_plain_lists_only(self):
        for obj in (None, 1, {}, (0,), "0", Sequence([0]), Similar()):
            self.assertRaises(ValueError, diff, obj, obj)
            self.assertRaises(ValueError, diff, [[0], obj], [[1], [0]])
            self.assertRaises(ValueError, diff, [[1], [0]], [[0], obj])
        self.assertRaises(ValueError, diff, Sequence([[0]]), [[0]])
        self.assertRaises(ValueError, diff, [[0]], Sequence([[0]]))

    def test_invalid_cells_after_a_difference(self):
        for obj in (-1, TOP+1, 3.0, True, False, Number(3), "1", [3], {}, Similar()):
            self.assertRaises(ValueError, diff, [[obj]], [[obj]])
            self.assertRaises(ValueError, diff, [[1, obj]], [[0, 0]])
            self.assertRaises(ValueError, diff, [[1], [], [0]], [[0], [], [obj]])

    def test_long_ragged_input(self):
        left = [[]]*10000 + [[None]*10000 + [0]]
        right = [[]]*10000 + [[None]*10000 + [TOP]]
        self.assertEqual(diff(left, right), [10000, 10000])


if __name__ == "__main__":
    unittest.main()
