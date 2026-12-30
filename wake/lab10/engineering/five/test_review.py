"""Counterexamples and checks against faults injected into in-memory copies."""

import unittest

from calendar_check import Decisions, check_run, check_shifts, decode, moves, starts
from witness import inspect_case, select


class ReviewTests(unittest.TestCase):
    def test_pair_has_same_local_input_and_opposite_cost(self):
        first = inspect_case("N1553")["runs"][0]
        second = inspect_case("N1554")["runs"][0]
        def focus(run):
            return next(item for item in run["items"] if item["side"] == "a"
                        and item["index"] == 3)
        self.assertEqual(focus(first)["local"], [[0, 2, 10, 12], [1, 5, 11], [0, 0, 0]])
        self.assertEqual(focus(first)["local"], focus(second)["local"])
        self.assertEqual((focus(first)["wait"], focus(second)["wait"]), (1, 1))
        self.assertEqual((first["summary"]["net"], second["summary"]["net"]), (4, -6))
        self.assertTrue(all(r["total"] == r["queue"] + r["service"] + r["wait"]
                            for x in (first, second) for r in x["items"]))

    def test_replay_separates_edited_and_physical_receipts(self):
        altered = inspect_case("D0800", "edit")["runs"]
        self.assertEqual([r["focus"] for r in altered], ["a", "b"])
        focal = next(i for i in altered[1]["items"] if i["side"] == "b" and i["arrival"] == 10)
        self.assertEqual(focal["local"][1], [4, 3])
        self.assertEqual(focal["physical_returns"], [4, 6])
        self.assertEqual(inspect_case("D0000", "pulse")["runs"], [])

    def test_unreported_return_does_not_enter_choice(self):
        tracker = Decisions()
        dates = ((0, 3, 6), (2, 4, 6))
        moves_in = ((0, 0, 1), (0, 0, 0))
        other = (2, 4, 8)
        tracker.replay("learn", dates, moves_in, ((1, 5, 7), other))
        with self.assertRaises(ArithmeticError):
            tracker.replay("learn", dates, moves_in, ((1, 6, 7), other))
        with self.assertRaises(ArithmeticError):
            tracker.replay("learn", dates, ((0, 0, 0), moves_in[1]), ((1, 5, 7), other))

    def test_altered_queue_or_missing_unit_detected(self):
        meta = select("dev_cases", "D1600")[0]
        dates = tuple(decode(meta[p]) for p in "ab")
        ref = starts(select("dev_now", "D1600")[0])
        trace = select("dev_learn", "D1600")[0]
        check_run(trace, "memory", 0, dates, ref)
        for change in ({"queue_a": "0"}, {"start_b": trace["start_b"][:-2]},
                       {"closed": "0"}, {"late_a": "0"}):
            with self.assertRaises(ArithmeticError):
                check_run(trace | change, "memory", 0, dates, ref)

    def test_shift_bit_flip_with_same_count(self):
        meta = select("dev_cases", "D1600")[0]
        dates = tuple(decode(meta[p]) for p in "ab")
        ref = starts(select("dev_now", "D1600")[0])
        plan = moves(select("dev_learn", "D1600")[0])
        ledger = select("dev_learn_shift", "D1600")[0]
        check_shifts(ledger, "memory", 0, dates, ref, plan)
        value = int(ledger["joint_bits"][1:], 16)
        self.assertTrue(0 < value.bit_count() < 81)
        first_one = value & -value
        first_zero = ~value & (value+1)
        ledger["joint_bits"] = "x" + format(value ^ first_one ^ first_zero, "x")
        with self.assertRaises(ArithmeticError):
            check_shifts(ledger, "memory", 0, dates, ref, plan)

    def test_empty_or_bad_request(self):
        with self.assertRaises(ValueError):
            inspect_case("N4000")
        with self.assertRaises(ValueError):
            inspect_case("lowercase")
        with self.assertRaises(ValueError):
            inspect_case("N0000", "unknown")


if __name__ == "__main__":
    unittest.main()
