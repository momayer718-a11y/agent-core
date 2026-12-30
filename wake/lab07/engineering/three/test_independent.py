"""Negative controls for the independent record reader."""

from copy import deepcopy
import unittest

from independent import rebuild, scope_changes


class ReceiptTests(unittest.TestCase):
    def setUp(self):
        # Two queries with two modes, and two ticks. One successful
        # substitution flags q1. Its failure is only known AFTER tick 2.
        self.old = [3, 1, 3, 1]
        self.codes = [[-1, 0, 0, 0], [1, 3, 3, 0], [1, 3, 3, 2]]
        self.changes = [2, 1, 3, 2]

    def replay(self, *, changes=None, codes=None, visible=None):
        return rebuild(self.old, [6, 0] if visible is None else visible, [0, 1],
                       self.codes if codes is None else codes,
                       self.changes if changes is None else changes, 1, {})

    def test_reveal_order(self):
        self.assertEqual(self.replay(), [0, 1, 2])
        with self.assertRaises(AssertionError):
            self.replay(changes=[1, 1, 3, 2])
        with self.assertRaises(AssertionError):
            self.replay(changes=[2, 2])
        with self.assertRaises(AssertionError):
            self.replay(changes=[2, 1])
        with self.assertRaises(AssertionError):
            self.replay(changes=[2, 1, 3, 2, 4, 2])

    def test_forged_reason_or_scope(self):
        for i in range(4):
            forged = deepcopy(self.codes)
            forged[1][i] ^= 1
            with self.assertRaises(AssertionError):
                self.replay(codes=forged)
        with self.assertRaises(AssertionError):
            self.replay(visible=[3, 0])

    def test_compare_scopes_without_private_state_numbers(self):
        a = dict(fields=["candidate"], codes=self.codes, changes=[self.changes])
        b = dict(fields=["candidate"], codes=[self.codes[0], [0, 0, 0, 0], self.codes[1], self.codes[2]],
                 changes=[[2, 1, 3, 2, 4, 3]])
        self.assertNotEqual(list(scope_changes(a)), list(scope_changes(b)))
        b["changes"] = [[2, 2, 3, 3]]
        self.assertEqual(list(scope_changes(a)), list(scope_changes(b)))
        b["changes"] = [[2, 2, 3, 3, 4, 0, 5, 1]]
        self.assertEqual(list(scope_changes(b))[0][-1], (4, [0, 0, 0]))


if __name__ == "__main__":
    unittest.main()
