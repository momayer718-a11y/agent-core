"""Hand checks with other widths and clocks, outside the research grids."""

import unittest

from ledger import costs, flags, limits, outcome
from rig import Rig, clearance, expand, inputs, make_job, note, pins, run, waiting, word
from spring import Linear, Spring


TOY = Rig(3, 0, None, 1, "count", 6, 2, 9, 5, 11, 0)


class RigTests(unittest.TestCase):
    def test_plate_and_block(self):
        self.assertEqual(pins(3, 5), (1, -1, 1))
        self.assertEqual(clearance(TOY, 5), -2)
        self.assertEqual(clearance(TOY._replace(right=1), 5), 2)
        self.assertEqual(clearance(TOY._replace(right=1, sign=-1), 5), -2)
        self.assertEqual([word(3, "link", i) for i in (0, 1, 2, 3, 9)], [0, 3, 3, 0, 1])

    def test_first_overlap_and_proven_wait(self):
        rows = run(TOY)
        self.assertEqual(rows[0], (0, 2, 0, 0, 25, 13, 25))
        self.assertEqual(rows[2], (2, 2, 6, 2, 18, 2, 18))
        self.assertEqual(rows[1], (1, -2, 6, 4, 16, -2, 16))
        self.assertEqual(waiting(rows), (1 << 17) - 2)
        self.assertEqual(note(3, rows[2]), ((-1, 1, -1), 6, 2, 12))
        self.assertEqual(inputs(TOY, rows, 1), [(0, ((-1, -1, -1), 0, 0, 25))])

    def test_returned_air_can_change_just_one_response(self):
        spring = Linear(3, 6, 14)
        spring.receive((-1, -1, -1), 0, 0, 25)
        self.assertEqual(spring.choose((1, -1, -1)), 6)
        spring.receive((1, -1, -1), 6, 4, 10)
        self.assertEqual(spring.choose((1, -1, -1)), 0)
        self.assertEqual(spring.choose((-1, 1, 1)), 6)

    def test_delayed_receipt_can_be_passed(self):
        rig = TOY._replace(lag=1)
        rows = run(rig, Spring)
        self.assertEqual(rows[2].known, 146)
        self.assertEqual([j for j, entry in inputs(rig, rows, 4)], [0, 1, 3])
        self.assertEqual([j for j, entry in inputs(rig, rows, 5)], [0, 1, 3, 2])

    def test_one_job_and_a_downstream_charge(self):
        old = run(TOY)
        new = expand(TOY, waiting(old) ^ (1 << 3))
        f = flags(TOY, old, new)
        self.assertEqual(f["changed"], 8)
        self.assertEqual(f["fresh_bracket"], 8)
        self.assertEqual(f["target"], 0)
        self.assertEqual(costs(new[3], 15), (13, 6, 18, 24))
        c, bills = outcome(TOY, old, new, f, 15)
        self.assertEqual([row.first_saving for row in bills], [3, 0, -3, -3])
        self.assertEqual((c["gain"], c["harmful"], c["clean_upstream_cart_loss"]), (1, 1, 1))
        self.assertEqual([r.remaining_saving for r in bills], [0]*4)

    def test_return_and_repeat(self):
        old = run(TOY)
        new = expand(TOY, waiting(old) ^ 8 ^ (1 << 11))
        f = flags(TOY, old, new)
        self.assertEqual(f["target"], 8)
        self.assertEqual(limits(TOY, 9), (20, 10, 9, 19))
        c, bills = outcome(TOY, old, new, f, 9)
        self.assertEqual(c["primary"], 1)
        self.assertEqual(bills[0].remaining_saving, 3)
        self.assertEqual(bills[0].startup, 25)
        self.assertEqual(bills[0].faster, 8 | (1 << 11))

    def test_mistake_breaks_clean_pass_with_same_target(self):
        old = run(TOY)
        new = expand(TOY, waiting(old) ^ 8 ^ (1 << 11) ^ (1 << 16))
        f = flags(TOY, old, new)
        c, bills = outcome(TOY, old, new, f, 9)
        self.assertEqual((c["target"], c["primary"], c["changed_at_end"]), (1, 0, 1))
        self.assertEqual([r.lost for r in bills], [7, 11, 0, 11])

    def test_no_latch_without_overload(self):
        rows = run(TOY._replace(tape="still"), Linear)
        self.assertEqual(waiting(rows), 0)
        self.assertEqual(rows[0], make_job(TOY, 0, 7, 0))


if __name__ == "__main__":
    unittest.main()
