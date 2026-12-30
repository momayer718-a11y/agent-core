"""The ledger is a separate research diagnostic, outside the integration API."""

from itertools import product
import unittest

from certificate import Ledger, diagnose


class CertificateTests(unittest.TestCase):
    def test_reroute_to_find_feasible_table(self):
        self.assertEqual(diagnose([1, 1], [1, 1], "???L", "LRLR", "0010", "1000"),
                         {"first": 3, "difference": 1, "variable": []})

    def test_six_edges_without_a_rectangle(self):
        ans = diagnose([1]*3, [1]*3, "??LL???L?", "LLR"*3, "100010001", "010001100")
        self.assertEqual(ans, {"first": None, "difference": None, "variable": [1, 2, 5, 6, 7, 9]})

    def test_fixed_gain_does_not_fix_the_first(self):
        ans = diagnose([1, 1], [1, 1], "????", "LRLR", "1010", "0101")
        self.assertEqual(ans, {"first": None, "difference": 0, "variable": [1, 2, 3, 4]})

    def test_an_earlier_mismatch_can_hide_later_variation(self):
        ledger = Ledger([1]*3, [1]*3, "R????????")
        self.assertEqual(ledger.first("LLR"*3), 1)
        self.assertIsNone(ledger.first("LLR"*3, [5, 1, 2, 3, 4, 6, 7, 8, 9]))
        self.assertEqual(ledger.variable, {4, 5, 7, 8})

    def test_both_margins_can_leave_multiple_positive_values(self):
        ledger = Ledger([2]*4, [0, 3, 4, 1], "?"*16)
        self.assertIsNone(ledger.difference("LLRR"*4, "0000"+"0101"*3, "0000"+"1010"*3))
        self.assertIsNone(ledger.first("LLRR"*4))

    def test_no_losses(self):
        self.assertEqual(diagnose([1], [0, 1], "L?", "LR", "10", "01"),
                         {"first": 0, "difference": 0, "variable": []})

    def test_bad_counts_or_impossible_evidence(self):
        for args in (([], [], ""), ((1,), [1], "?"), ([True], [1], "?"),
                     ([0], [0.0], "?"), ([-1], [-1], "?"), ([2], [2], "?"),
                     ([0], [1], "?"), ([1], [1], "L"), ([0], [0], "R"),
                     ([1], [1], ""), ([1], [1], "x"), ([1], [1], None),
                     ([1]*3, [1]*3, "?LL?LLL??")):
            self.assertRaises(ValueError, Ledger, *args)

    def test_rectangular_totals_and_reverse_order_against_completions(self):
        old, a, b = "RLLLRR", "100101", "011010"
        order = [6, 5, 4, 3, 2, 1]
        for width in (2, 3):
            counts = {}
            for tape in map("".join, product("LR", repeat=6)):
                r = [tape[i:i+width].count("R") for i in range(0, 6, width)]
                c = [tape[i::width].count("R") for i in range(width)]
                counts[tape] = tuple(r), tuple(c)
            for shown in map("".join, product("LR?", repeat=6)):
                groups = {}
                for tape, key in counts.items():
                    if all(v == "?" or v == x for v, x in zip(shown, tape)):
                        groups.setdefault(key, []).append(tape)
                for (r, c), tapes in groups.items():
                    possible_t, possible_d = set(), set()
                    for tape in tapes:
                        bad = [i for i in range(6) if old[i] != tape[i]]
                        possible_t.add(min((6-i for i in bad), default=0))
                        possible_d.add(sum(int(a[i]) - int(b[i]) for i in bad))
                    answer = diagnose(list(r), list(c), shown, old, a, b, order)
                    self.assertEqual(answer["first"], min(possible_t) if len(possible_t) == 1 else None)
                    self.assertEqual(answer["difference"], min(possible_d) if len(possible_d) == 1 else None)
                    self.assertEqual(answer["variable"],
                                     [i+1 for i in range(6) if len({t[i] for t in tapes}) > 1])

    def test_invalid_comparisons(self):
        ledger = Ledger([1], [1, 0], "??")
        self.assertRaises(ValueError, ledger.first, "XX")
        for order in ([True, 2], [0, 1], (1, 2), [2, 2], [1]):
            self.assertRaises(ValueError, ledger.first, "RL", order)
        for args in (("RX", "01", "10"), ("LR", "10", "00"),
                     ("LR", "1", "01"), ("LR", "X0", "01")):
            self.assertRaises(ValueError, ledger.difference, *args)


if __name__ == "__main__":
    unittest.main()
