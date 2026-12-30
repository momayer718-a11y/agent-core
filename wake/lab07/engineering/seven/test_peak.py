"""Local counterfactuals on small records outside both plate schedules."""

import unittest

from channels import Complete
from forks import alter, read_peaks, resume
from ledger import flags, low
from peak import Peak
from rig import Rig, inputs, pins, run


NOTES = [((-1, -1), 6, 2, 12), ((1, -1), 6, 4, 10), ((-1, 1), 6, 2, 12)]


class PeakTests(unittest.TestCase):
    def test_a_new_combination_releases_then_restores(self):
        agreed, summed = Peak(2, 6, 14), Complete(2, 6, 14)
        for drive in (agreed, summed):
            drive.receive((-1, -1), 0, 0, 25)
            for entry in NOTES:
                drive.receive(*entry)
        self.assertEqual(agreed.strain, [-2, 6, -2, -2])
        self.assertEqual(agreed.choose((1, 1)), 0)
        self.assertEqual(agreed.choose((-1, 1)), 6)
        self.assertEqual(summed.choose((1, 1)), 6)

    def test_losing_one_association_leaves_a_tie(self):
        drive = Peak(2, 6, 14)
        drive.engaged = True
        for entry in alter(NOTES, "omit"):
            drive.receive(*entry)
        self.assertEqual(drive.verdict((1, 1)), "split")
        self.assertEqual(drive.choose((1, 1)), 6)

    def test_intervention_keeps_receipt_costs_in_place(self):
        for mode, order in (("rotate", (2, 0, 1)), ("swap", (0, 2, 1))):
            changed = alter(NOTES, mode)
            self.assertEqual([r[0] for r in changed], [NOTES[i][0] for i in order])
            self.assertEqual([r[1:] for r in changed], [r[1:] for r in NOTES])
        self.assertEqual(alter(NOTES, "reverse"), NOTES[::-1])
        self.assertEqual(alter(NOTES, "clear"), [])
        self.assertEqual(alter([], "swap"), [])

    def test_late_records_arrive_after_edit(self):
        r = Rig(3, 0, None, 1, "count", 6, 2, 9, 5, 11, 1)
        old, factual = run(r), run(r, Peak)
        f = flags(r, old, factual)
        cut = low(f["changed"] & f["first_pattern"])
        self.assertIsNotNone(cut)
        self.assertEqual(resume(r, factual, cut, "reverse"), factual)
        other = resume(r, factual, cut, "clear")
        self.assertEqual(other[:cut], factual[:cut])
        self.assertEqual(other[cut].wait, 6)
        self.assertEqual(factual[cut].wait, 0)
        drive = Peak(3, 6, 14)
        drive.engaged = True
        before = {j for j, n in inputs(r, other, cut)}
        for j, entry in inputs(r, other, cut+1):
            if j not in before:
                drive.receive(*entry)
        self.assertEqual(other[cut+1].wait, drive.choose(pins(3, other[cut+1].pattern)))

    def test_no_information_no_override(self):
        r = Rig(3, 0, None, -1, "still", 6, 2, 9, 5, 11, 0)
        rows = run(r, Peak)
        markers, votes = read_peaks(r, rows, None, 1)
        self.assertNotIn("cut", markers)
        self.assertEqual(votes["empty"], 2)
        self.assertEqual(resume(r, rows, None, "omit"), rows)
        self.assertNotIn("yes", votes)


if __name__ == "__main__":
    unittest.main()
