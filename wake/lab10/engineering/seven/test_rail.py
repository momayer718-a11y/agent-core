"""Small boundary calendars outside the two registered grids."""

import unittest
from dataclasses import replace

from linebook import assess, row, scenario
from rail import Case, crossbar, engage, touch, unload, work


LINE = Case("edge", 40, 6, 1, 1, 1, 0, 5, 5, "none", 1, 1)


class MechanicalChecks(unittest.TestCase):
    def test_crossbar(self):
        self.assertEqual([crossbar(i) for i in range(5)], [1, 1, 1, 0, 0])
        self.assertEqual(engage(0, 2), engage(1, 1))

    def test_discharge_times_include_waiting(self):
        self.assertEqual(unload(6, 5), (13, 2, 5))
        self.assertEqual(unload(4, 5), (10, 7, 4))
        self.assertEqual(unload(4, 4), (10, 8, 4))
        self.assertEqual(unload(10, 1), (16, 2, 8))
        self.assertEqual(unload(4, 1), (10, 2, 2))

    def test_two_separated_contacts(self):
        seq = tuple(work(LINE))
        self.assertEqual((seq[2].left, seq[2].right, seq[2].ridge), (39, 1, True))
        self.assertEqual((seq[7].left, seq[7].right), (21, 19))
        r = scenario(LINE, seq, engage)
        self.assertEqual(r["live"].direct, (0, 0, 0, 1, 0, 0, 0, 1, 0))
        self.assertEqual(r["live"].contacts[3][:4], (4, 4, 1, 1))
        self.assertEqual(r["live"].contacts[4][:4], (0, 0, 5, 5))
        self.assertEqual(r["erase"].direct, (0, 0, 0, 0, 0, 0, 0, 1, 0))
        self.assertEqual(r["erase"].times[2], r["live"].times[2])
        self.assertEqual(assess(LINE, seq, r)["success"], 1)
        self.assertEqual(row(LINE, r["live"], r["gear"])["delta_a"], "...f...f.")

    def test_consumption_by_the_intervening_piece(self):
        for shape, extra in (("far", (3, 3)), ("one", (0, 3)), ("both", (0, 0))):
            case = replace(LINE, insert=shape)
            actual = list(touch(case, tuple(work(case))))
            self.assertEqual(actual[4][:2], extra)

    def test_end_is_not_evidence_of_return(self):
        case = replace(LINE, last=0)
        jobs = tuple(work(case))
        result = assess(case, jobs, scenario(case, jobs, engage))
        self.assertEqual((result["edge"], result["both_single"], result["success"]), (1, 0, 0))

    def test_front_success_can_delay_another_job(self):
        case = replace(LINE, phase=5)
        jobs = tuple(work(case))
        result = assess(case, jobs, scenario(case, jobs, engage))
        self.assertEqual((result["slower"], result["jams"], result["change"]), (2, 0, 2))
        self.assertEqual(result["label"], "harm")

    def test_stamp_cost_not_dropped_on_erasure(self):
        jobs = tuple(work(LINE))
        r = scenario(LINE, jobs, engage)
        self.assertEqual(r["gear"].times[2][0], 14)
        self.assertEqual(r["blank"].times[2][0], 12)
        self.assertEqual(r["erase"].times[2][0], 14)


if __name__ == "__main__":
    unittest.main()
