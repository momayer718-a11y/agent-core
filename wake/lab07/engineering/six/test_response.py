"""Checks of local inputs and controls using only non-grid clocks."""

import unittest

from first import primary
from respond import calendar, speed
from rules import cautious, relaxed
from second import change_memory, outcome, pair_test
from world import Scene, kept, play, view_at


def toy(shift, early, plant="heat", lag=0):
    return Scene(10, 31, 4, 6, 2, 5, lag, plant, shift, early, 0)


class ResponseTests(unittest.TestCase):
    def test_position_matters_for_two_fast_returns(self):
        a, b = toy(1, 2), toy(0, 3)
        x, y = [view_at(kept(scene), 0, 6) for scene in (a, b)]
        self.assertEqual(x[5][3], y[5][3])
        self.assertEqual([speed(4, v) for v in (x, y)], [0, 0])
        self.assertEqual([relaxed(4, v) for v in (x, y)], [0, 4])
        self.assertEqual([cautious(4, v) for v in (x, y)], [4, 4])

    def test_new_receipt_can_move_an_action_only_after_the_event(self):
        scene = toy(1, 2)
        real = play(scene, relaxed)
        masked = play(scene, relaxed, edit=change_memory(scene, "hide"))
        swapped = play(scene, relaxed, edit=change_memory(scene, "swap"))
        self.assertEqual(real[0][:6], masked[0][:6])
        self.assertEqual(swapped, masked)
        self.assertEqual(real[0][6][1], 0)
        self.assertEqual(masked[0][6][1], 4)
        self.assertEqual(masked, kept(scene))

    def test_exact_receipt_cut_and_next_decision(self):
        self.assertEqual(outcome(toy(1, 2, lag=26), relaxed, "actual")[2], 6)
        self.assertEqual(outcome(toy(1, 2, lag=27), relaxed, "actual")[2], 7)
        self.assertIsNone(outcome(toy(1, 2, lag=160), relaxed, "actual")[2])
        self.assertEqual(outcome(toy(1, 2, lag=160), calendar, "actual")[2], 6)

    def test_matching_trigger_delay(self):
        scene = toy(1, 3)
        self.assertEqual(outcome(scene, cautious, "actual")[2], 6)
        self.assertEqual(outcome(toy(0, 4), cautious, "actual")[2], None)
        self.assertEqual(outcome(toy(1, 4, "light"), cautious, "actual")[2], 6)

    def test_pair_success_requires_evidence_and_no_natural_loss(self):
        for x, result in ((0, [0, 0]), (2, [1, 1]), (3, [1, 0])):
            a, b = toy(0, x), toy(1, x)
            left, right = [outcome(scene, relaxed, "actual") for scene in (a, b)]
            fields, counts = pair_test(primary(a), left, right, "actual")
            self.assertEqual(fields[-2:], result)
            self.assertEqual(counts["fork_without_evidence"], 0)


if __name__ == "__main__":
    unittest.main()
