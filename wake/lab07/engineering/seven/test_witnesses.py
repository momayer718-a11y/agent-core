"""Exact cases from the held record. Run in the standalone study directory."""

from itertools import islice
import unittest

from explain import add_note
from ledger import costs
from receipt_check import lines
from rig import Job, Rig, expand, make_job, note
from witness_check import shortest


def row(name, index):
    return next(islice(lines(name), index, None))


def example(index):
    base = row("held_base", index)
    plan = Rig(*base["rig"])
    original = [Job(*j) for j in base["rows"]]
    mask = row("held_peak", index)["events"]["actual"]
    return plan, original, expand(plan, mask)


class WitnessTests(unittest.TestCase):
    def test_shorter_path_beats_earlier_index(self):
        plan, original, actual = example(8)
        bank = {(False, 31): (1, ())}
        available = set()
        for i, job in enumerate(actual[:29]):
            bank = add_note(bank, i, job, 31)
            if 2*job.air != job.wait:
                available.add(i)
        self.assertEqual(actual[29].pattern, 29)
        self.assertEqual(bank[True, 29], (1, (1, 4, 24)))
        self.assertEqual(shortest(available, actual, 29), [1, 4, 24])
        self.assertEqual(1 ^ 2 ^ 3 ^ 4 ^ 25, 29)

    def test_three_earlier_boards_explain_one_exception(self):
        plan, old, actual = example(8)
        self.assertEqual([2*r.air-r.wait for r in actual[2:5]], [-2, 2, -2])
        self.assertEqual([j.wait for j in actual[4:7]], [6, 0, 6])
        self.assertEqual([j.pattern for j in actual[2:6]], [2, 3, 4, 5])
        self.assertEqual((actual[37].pattern, actual[37].wait), (5, 0))
        self.assertEqual(row("witnesses", 8)["cut"], [5, 4, 1])
        edit = row("held_forks", 8)["action"]["omit"]
        self.assertEqual(row("held_peak", 8)["events"]["actual"] ^ edit, 1 << 5)

    def test_two_transport_times_flip_the_cost(self):
        _, old, actual = example(8)
        for q, expected in ((14, -3), (17, 3), (12, 0)):
            diff = tuple(a-b for a, b in zip(costs(old[5], q), costs(actual[5], q)))
            self.assertEqual(diff, (3, 0, expected, expected))

    def test_unchanged_local_receipt_can_require_opposite_actions(self):
        a, x, left = example(8)
        b, y, right = example(104)
        self.assertEqual(note(5, left[0]), note(5, right[0]))
        self.assertEqual(left[1].pattern, right[1].pattern)
        self.assertEqual([z[1].finish-make_job(k, 1, 1, 0).finish
                          for k, z in ((a, x), (b, y))], [3, -6])

    def test_last_returned_need_not_be_last_arrival(self):
        witness = row("witnesses", 329)
        self.assertEqual(witness["cut"], [24, 22, 0])
        self.assertIn([24, 1, [0, 10, 18], 1], witness["proofs"])
        self.assertNotIn(23, row("held_forks", 329)["delivered"])


if __name__ == "__main__":
    unittest.main()
