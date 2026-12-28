"""Acceptance with a separate deadline oracle and additional unseen schedules."""

import unittest
from itertools import product

from . import study as s


def deadline(ticket, world):
    # Count matured deadlines without calling the learner or the study's referee.
    now, events = ticket
    counts_auto, inclusive = world
    first = min(t for k, t in events if k == "C")
    due = first + (10 if inclusive else 11)
    qualifying = {"H", "A"} if counts_auto else {"H"}
    return now >= due and not any(k in qualifying and t < due for k, t in events)


class CharterTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.report = s.run()
        cls.past, cls.pool, cls.test = s.corpora()
        cls.edits = s.mutate(cls.pool)

    def test_no_overlap_or_world_leak_in_history(self):
        known = set(self.past + self.pool + self.edits)
        self.assertTrue(known.isdisjoint(self.test))
        for x in self.past:
            self.assertEqual(len({deadline(x, w) for w in s.WORLDS}), 1)
        for w, x in product(s.WORLDS, (*known, *self.test)):
            self.assertEqual(deadline(x, w), s.referee(x, w))

    def test_lower_bound_without_new_information(self):
        # Enumerate every constant answer independently per ticket.
        votes = [[deadline(x, w) for w in s.WORLDS] for x in self.test]
        floor = sum(min(r.count(True), r.count(False)) for r in votes)
        self.assertEqual(
            (len(votes), sum(len(set(r)) > 1 for r in votes), floor), (428, 136, 220)
        )
        self.assertEqual(self.report["forced_total_error_floor"], floor)
        self.assertEqual(
            sum(w["first_fit"]["wrong"] for w in self.report["worlds"]), floor
        )

    def test_ablation_and_random_pair_control(self):
        rows = self.report["worlds"]
        self.assertEqual(
            [r["fixed_exhausted"]["unknown"] for r in rows], [12, 33, 0, 26]
        )
        self.assertEqual([r["cold_questions"] for r in rows], [9, 10, 8, 9])
        for r in rows:
            self.assertEqual(sum(r["cold_active"].values()), 0)
            self.assertEqual(len(r["queries"]), 2)
            self.assertEqual(r["history_only"]["unknown"], 169)
            self.assertEqual(r["random_two"]["pairs"], 2016)
            self.assertLess(
                r["active"]["unknown"] * 2016, r["random_two"]["total_unknown"]
            )
            self.assertEqual(sum(r["expanded"].values()), 0)
            self.assertEqual(r["remaining"], 4)

    def test_replay_with_separate_oracle_and_transfer(self):
        for w, row in zip(s.WORLDS, self.report["worlds"], strict=True):
            ps = s.constrain(s.synthesize(), ((x, deadline(x, w)) for x in self.past))
            self.assertEqual(len(ps), 48)
            for pool, reported in [
                (self.pool, row["queries"] + row["fixed_extra"]),
                (self.edits, row["invented"]),
            ]:
                ps, asked = s.resolve(ps, pool, lambda x, w=w: deadline(x, w), len(ps))
                self.assertEqual(asked, reported)
                self.assertIsNone(s.choose(ps, pool))
            # New schedules include replies at time zero, simultaneous events,
            # repeated bot and human replies, and an earlier internal note.
            for h, a, age in product((0, 4, 9, 10, 11, 20), repeat=3):
                events = (
                    ("N", 97),
                    ("C", 100),
                    ("H", 100 + h),
                    ("A", 100 + a),
                    ("A", 105),
                    ("H", 116),
                    ("C", 103),
                )
                x = 100 + age, tuple(e for e in events if e[1] <= 100 + age)
                self.assertEqual(s.decide(ps, x), deadline(x, w))

    def test_omitted_variable_breaks_unanimity_guarantee(self):
        case = self.report["hidden_content"]
        self.assertEqual(case["before"], {"wrong": 1, "unknown": 0, "conflict": 0})
        self.assertEqual(case["after"], "conflict")
        self.assertEqual(
            s.constrain(
                s.synthesize(), [(case["ticket"], label) for label in case["labels"]]
            ),
            (),
        )


if __name__ == "__main__":
    unittest.main()
