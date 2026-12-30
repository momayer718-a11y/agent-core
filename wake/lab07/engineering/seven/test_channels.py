"""Algebra and command checks on synthetic receipts, without research tapes."""

from itertools import product
import unittest

from channels import Complete, Coupled, Current, Permanent, Repeat, products


class ChannelTests(unittest.TestCase):
    def test_first_two_orders(self):
        self.assertEqual(products((1, -1, 1), (1, 2)), (1, -1, 1, -1, 1, -1))
        spring = Coupled(3, 6, 14)
        spring.receive((1, -1, 1), 6, 4, 10)
        self.assertEqual(spring.strain, [2, -2, 2, -2, 2, -2])

    def test_summing_all_orders(self):
        for m in range(1, 5):
            for a in product((-1, 1), repeat=m):
                bank = Complete(m, 4, 9)
                bank.impress(a, -3)
                for b in product((-1, 1), repeat=m):
                    self.assertEqual(bank.total(b), -3*(2**m) if a == b else 0)

    def test_whole_plate_matches_even_with_conflicting_evidence(self):
        full, direct = Complete(3, 6, 14), Repeat(3, 6, 14)
        x, y = (1, 1, -1), (1, 1, 1)
        for reading in ((x, 0, 0, 15), (x, 6, 5, 9), (x, 6, 1, 13), (y, 6, 4, 10)):
            for drive in (full, direct):
                drive.receive(*reading)
            for candidate in product((-1, 1), repeat=3):
                self.assertEqual(full.choose(candidate), direct.choose(candidate))
        self.assertEqual(full.choose(x), 6)
        self.assertEqual(full.choose(y), 0)

    def test_first_positive_is_permanent_only_in_control(self):
        fixed, sticky = Current(2, 6, 10), Permanent(2, 6, 10)
        for drive in (fixed, sticky):
            drive.receive((-1, 1), 0, 0, 15)
            self.assertEqual(drive.choose((-1, -1)), 6)
            drive.receive((1, 1), 6, 4, 6)
            drive.receive((-1, -1), 6, 1, 9)
        self.assertEqual(fixed.choose((-1, 1)), 6)
        self.assertEqual(sticky.choose((-1, 1)), 0)


if __name__ == "__main__":
    unittest.main()
