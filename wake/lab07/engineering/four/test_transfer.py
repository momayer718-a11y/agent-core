"""Toy pairs outside the five-position transfer calendar."""

import unittest

from pairs import exchange, mirror
from transfer import Transfer


class PairTests(unittest.TestCase):
    def test_swap_is_involutive(self):
        for i in range(-1, 32):
            self.assertEqual(exchange(exchange(i)), i)
        row = [7, 1, 2, 0, 3, 2, 4, -1, 0, 1, 2, 3, 4, 5, 6, 7]
        self.assertEqual(mirror(mirror(row)), row)

    def test_copy_has_no_local_influence(self):
        for engine in ("queue", "heat"):
            local = Transfer(engine, 1, 1, [(3, 5), (6, 1)], "clear")
            copy = Transfer(engine, 1, 1, [(3, 5), (6, 1)], "copy")
            for i in range(4):
                a, b = local.advance(i), copy.advance(i)
                self.assertEqual(a[:7], b[:7])
                self.assertEqual(a[7:], [2, 1])
                self.assertEqual(b[7:], [0, 0])

    def test_issue_and_visible_times(self):
        cases = [Transfer("queue", 3, 0, [(2, 3)], mode) for mode in ("clear", "noise", "late", "gaps")]
        for i in range(3):
            base, extra, delay, missing = [case.advance(i) for case in cases]
            self.assertEqual(base[3:], extra[3:])
            self.assertEqual(sum(extra[1:3]), sum(base[1:3]) + 1)
            self.assertEqual(delay[6], base[6] + 5)
            self.assertEqual(missing[6], -1 if i else base[6])


if __name__ == "__main__":
    unittest.main()
