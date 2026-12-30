"""Tests for a receipt-prefix certificate. No import from other components."""

import copy
import itertools
import unittest

from corework.prefixcert import certify


MAX = (1 << 63) - 1


class Number(int):
    pass


class Array(list):
    pass


def by_receipt(stamps):
    """Independent event scan. Admit a target only when its required set is present."""
    arrived = set()
    trace = [[None, None] for _ in stamps]
    required = {}
    previous = set()
    events = []
    for i, row in enumerate(stamps):
        for col, stamp in enumerate(row):
            if stamp is not None:
                events.append((stamp, i, col))
        for col in (0, 1):
            required[i, col] = previous | {(i, k) for k in range(col+1)}
        previous.update((i, c) for c in range(5))
    for tick, i, col in sorted(events):
        arrived.add((i, col))
        for (j, c), group in required.items():
            if trace[j][c] is None and group <= arrived:
                trace[j][c] = tick
    return trace


def small_grid():
    """Every pair of rows over missing, zero and a positive receipt time."""
    total = 0
    for cells in itertools.product((None, 0, 3), repeat=10):
        stamps = [list(cells[:5]), list(cells[5:])]
        got = certify(stamps)
        wanted = by_receipt(stamps)
        if got != wanted:
            raise AssertionError((stamps, got, wanted))
        total += 1
    return total


class CertificateTests(unittest.TestCase):
    def test_empty_and_first_arrival(self):
        self.assertEqual(certify([]), [])
        self.assertEqual(certify([[7, None, 0, 8, None]]), [[7, None]])
        self.assertEqual(certify([[None, 2, 3, 4, 5]]), [[None, None]])
        self.assertEqual(certify([[4, 1, None, None, None]]), [[4, 4]])

    def test_full_previous_rows_and_no_future(self):
        stamps = [[6, 8, 12, 43, 11], [5, 53, 0, 3, 82], [7, 6, 0, None, 91]]
        self.assertEqual(certify(stamps), [[6, 8], [43, 53], [82, 82]])
        for i in range(4):
            self.assertEqual(certify(stamps[:i]), certify(stamps)[:i])

    def test_each_prior_field_can_decide(self):
        for col in range(5):
            first = [0]*5
            first[col] = MAX
            self.assertEqual(certify([first, [1]*5])[-1], [MAX, MAX])
            first[col] = None
            self.assertEqual(certify([first, [MAX]*5, [0]*5])[-2:], [[None, None]]*2)

    def test_times_can_tie_arrive_out_of_order_or_be_zero(self):
        self.assertEqual(certify([[0]*5, [0]*5, [0]*5]), [[0, 0]]*3)
        self.assertEqual(certify([[MAX]*5, [0]*5]), [[MAX, MAX]]*2)
        values = [4, 2, 8, 1, 3]
        for order in itertools.permutations(values):
            row = [list(order), list(reversed(order))]
            self.assertEqual(certify(row), by_receipt(row))

    def test_current_wait_only_blocks_second_and_later(self):
        stamps = [[0, 1, 2, 3, 4], [5, None, 6, 7, 8], [10]*5]
        self.assertEqual(certify(stamps), [[0, 1], [5, None], [None, None]])
        stamps[1][1] = 20
        self.assertEqual(certify(stamps), [[0, 1], [5, 20], [20, 20]])

    def test_bad_shapes(self):
        for outer in (None, 0, True, {}, "grid", (), Array(), iter([])):
            with self.assertRaises(ValueError):
                certify(outer)
        for bad in (None, (), [0]*4, [0]*6, (0,)*5, "01234", {}, Array([0]*5), True, iter([0]*5)):
            with self.assertRaises(ValueError):
                certify([[None]*5, bad])

    def test_every_column_validated_even_after_permanent_gap(self):
        for bad in (True, False, -1, MAX+1, 2**300, 0.0, 1.5, "0", b"1", [], {}, (),
                    Number(0), Number(MAX), object()):
            for col in range(5):
                row = [0]*5
                row[col] = bad
                for data in ([row], [[None]*5, [0]*5, row]):
                    with self.assertRaises(ValueError):
                        certify(data)

    def test_no_aliases_or_mutation(self):
        repeated = [0]*5
        rows = [repeated, repeated, [1]*5]
        saved = copy.deepcopy(rows)
        result = certify(rows)
        result[0][0] = None
        self.assertEqual(result[1], [0, 0])
        self.assertEqual(rows, saved)
        self.assertEqual(certify(rows), [[0, 0], [0, 0], [1, 1]])
        rows[2][4] = -1
        bad = copy.deepcopy(rows)
        with self.assertRaises(ValueError):
            certify(rows)
        self.assertEqual(rows, bad)

    def test_large_input(self):
        n = 100000
        result = certify([[0, 0, 0, 0, i] for i in range(n)])
        self.assertEqual(len(result), n)
        self.assertEqual(result[-1], [n-2, n-2])

    def test_small_grid(self):
        self.assertEqual(small_grid(), 59049)


if __name__ == "__main__":
    unittest.main()
