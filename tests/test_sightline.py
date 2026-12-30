"""Contract checks for the local decision frame."""

from copy import deepcopy
import json
import unittest

from corework.sightline import frame


MAX = 2**63 - 1


class Clock(int):
    pass


class Table(list):
    pass


class SightlineTests(unittest.TestCase):
    def check(self, rows, at, expected):
        snapshot = deepcopy(rows)
        actual = frame(rows, at)
        self.assertEqual(rows, snapshot)
        self.assertEqual(actual, expected)
        self.assertIs(type(actual), list)
        self.assertIsNot(actual, rows)
        self.assertEqual(json.loads(json.dumps(actual)), expected)
        for old, new in zip(rows, actual):
            self.assertIs(type(new), list)
            self.assertIsNot(old, new)
            for cell in new:
                if cell is not None:
                    self.assertIs(type(cell), int)
        return actual

    def invalid(self, rows, at):
        snapshot = deepcopy(rows)
        with self.assertRaises(ValueError):
            frame(rows, at)
        self.assertEqual(rows, snapshot)

    def test_no_prior_arrival(self):
        self.check([], 0, [])
        self.check([], MAX, [])

    def test_exact_submission_and_receipt_boundaries(self):
        rows = [[1, 2, 5, 6, 8]]
        self.check(rows, 4, [[3, 2, None, None, None]])
        self.check(rows, 5, [[4, 2, 4, None, None]])
        self.check(rows, 6, [[5, 2, 4, None, None]])
        self.check(rows, 7, [[6, 2, 4, None, None]])
        self.check(rows, 8, [[7, 2, 4, 5, 7]])
        self.check(rows, 9, [[8, 2, 4, 5, 7]])

    def test_order_is_arrival_even_if_every_other_order_differs(self):
        rows = [[0, 6, 12, 13, 13], [1, 0, 5, 6, 30], [2, 1, 3, 7, 7], [3, 0, 3, 4, 8]]
        self.check(rows, 8, [[8, 6, None, None, None], [7, 0, 4, None, None],
                             [6, 1, 1, 5, 5], [5, 0, 0, 1, 5]])
        self.check(rows, 30, [[30, 6, 12, 13, 13], [29, 0, 4, 5, 29],
                              [28, 1, 1, 5, 5], [27, 0, 0, 1, 5]])

    def test_old_wait_visible_before_it_finishes(self):
        self.check([[0, 10, 12, 13, 15]], 2, [[2, 10, None, None, None]])

    def test_same_tick_read_all_events(self):
        rows = [[0, 2, 5, 6, 6], [1, 0, 1, 3, 5], [2, 0, 2, 5, 5], [3, 2, 5, 8, 9]]
        self.check(rows, 5, [[5, 2, 5, None, None], [4, 0, 0, 2, 4],
                             [3, 0, 0, 3, 3], [2, 2, 2, None, None]])

    def test_future_edits_have_no_early_effect(self):
        left = [[0, 0, 0, 1, 9], [1, 1, 5, 7, 7]]
        right = [[0, 0, 0, 6, 6], [1, 1, 9, 10, 11]]
        self.assertEqual(frame(left, 4), frame(right, 4))
        self.assertNotEqual(frame(left, 5), frame(right, 5))
        self.assertEqual(frame(left[:1], 5), frame(right[:1], 5))
        self.assertNotEqual(frame(left[:1], 6), frame(right[:1], 6))

    def test_origin_translation_does_not_shift_wait(self):
        rows = [[0, 1, 4, 5, 5], [2, 0, 2, 4, 9], [5, 4, 9, 11, 12]]
        k = MAX - 12
        moved = [[a+k, h, s+k, d+k, r+k] for a, h, s, d, r in rows]
        for at in range(6, 13):
            self.assertEqual(frame(rows, at), frame(moved, at+k))

    def test_large_valid_and_no_wraparound(self):
        self.check([[0, MAX-1, MAX-1, MAX, MAX], [MAX-1, 0, MAX-1, MAX, MAX]],
                   MAX, [[MAX, MAX-1, MAX-1, MAX, MAX], [1, 0, 0, 1, 1]])
        self.invalid([[1, MAX, MAX-1, MAX, MAX]], MAX)
        self.invalid([[0, MAX, MAX, MAX, MAX]], MAX)

    def test_fresh_rows_and_stable_input(self):
        rows = [[0, 0, 0, 2, 2], [1, 0, 1, 2, 2]]
        expect = [[2, 0, 0, 2, 2], [1, 0, 0, 1, 1]]
        current = self.check(rows, 2, expect)
        current[0][0] = None
        current[1].append(99)
        current.clear()
        self.assertEqual(frame(rows, 2), expect)
        self.assertIsNot(frame([], 2), frame([], 2))

    def test_strict_decision_tick_even_when_empty(self):
        for bad in (True, False, None, 0.0, "3", [], {}, Clock(1), -1, MAX+1):
            self.invalid([], bad)

    def test_plain_list_required_at_both_levels(self):
        good = [0, 0, 0, 1, 1]
        for bad in (None, True, 1, "12345", {}, (), (good,), Table(), Table([good])):
            self.invalid(bad, 2)
        for bad in (None, False, 1, "12345", {"a": 1}, tuple(good), Table(good), [],
                    good[:-1], good+[None], [good]):
            self.invalid([bad], 2)

    def test_invalid_numeric_fields_even_when_masked(self):
        for i in range(5):
            for value in (None, True, False, 1.0, -1, MAX+1, "1", [], {}):
                row = [0, 1, 3, 4, 5]
                row[i] = value
                self.invalid([row], 2)
            row = [0, 1, 3, 4, 5]
            row[i] = Clock(row[i])
            self.invalid([row], 2)

    def test_bool_that_would_be_a_valid_integer(self):
        for row in ([False, 0, 0, 1, 1], [0, True, 1, 2, 2], [0, 1, True, 2, 2],
                    [0, 0, 0, True, 1], [0, 0, 0, 1, True]):
            self.invalid([row], 2)

    def test_arrivals_are_strictly_ordered_and_earlier(self):
        a, b = [0, 1, 1, 2, 2], [2, 0, 2, 3, 3]
        self.invalid([a], 0)
        self.invalid([a, b], 1)
        self.invalid([a, b], 2)
        self.invalid([a, a], 3)
        self.invalid([b, a], 3)

    def test_invalid_timeline_and_invalid_suffix(self):
        for bad in ([2, 0, 1, 3, 4], [2, 2, 3, 4, 5], [2, 1, 3, 3, 4],
                    [2, 1, 8, 5, 8], [2, 2, 8, 10, 9]):
            self.invalid([[0, 0, 0, 1, 1], bad], 3)


if __name__ == "__main__":
    unittest.main()
