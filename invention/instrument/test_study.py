import math
import sys
import unittest

from .study import (
    calibration,
    exact,
    execute,
    instrument,
    label,
    mutate,
    samples,
    study,
    synthesize,
)


class InstrumentTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.runs = study()["runs"]

    def test_blind_judge_ignores_the_radius_and_checks_real_error(self):
        row = dict(instrument(3, 4), r=0.0)
        self.assertTrue(exact(row, 2.0))
        self.assertFalse(exact(row, 2.0 + 5 * math.ulp(2.0)))
        self.assertTrue(exact(instrument(-3, 4), 8.0))
        for bad in (None, math.nan, math.inf, -1.0, 0.0):
            self.assertFalse(exact(row, bad))
        tiny = samples()["tiny_output"][0]
        self.assertTrue(0 < label(tiny) < sys.float_info.min)
        self.assertTrue(exact(tiny, label(tiny)))
        self.assertFalse(exact(tiny, 0.0))

    def test_probe_and_blind_data_separate(self):
        initial = calibration()
        probes = list(mutate(initial[0]))
        self.assertEqual(len(probes), 246)
        seen = {(r["x"], r["y"]) for r in initial + probes}
        unseen = {(r["x"], r["y"]) for group in samples().values() for r in group}
        self.assertEqual(len(unseen), 448)
        self.assertFalse(seen & unseen)

    def test_same_synthesizer_other_goal(self):
        rows = calibration()
        goals = [row["x"] ** 2 - row["y"] ** 2 for row in rows]

        def accept(values):
            return sum(1 << i for i, v in enumerate(values) if v == goals[i])

        tree, _ = synthesize(rows, accept, depth_limit=0)
        self.assertIsNotNone(tree)
        for x, y in [(-7, 5), (4, 0), (9, -12)]:
            self.assertEqual(execute(tree, instrument(x, y)), x * x - y * y)

    def test_intermediate_methods_have_distinct_regressions(self):
        candidates = [step for step in self.runs["replay"] if step["program"]]
        self.assertEqual(candidates[0]["program"], "(r - x)")
        self.assertEqual(candidates[0]["blind_passed"]["thin"], 0)
        self.assertEqual(candidates[1]["blind_passed"]["thin"], 64)
        self.assertEqual(candidates[1]["blind_passed"]["reversed"], 0)
        main = self.runs["reverse_main"][-1]
        self.assertIn(main["program"], [s["program"] for s in candidates])
        self.assertEqual(main["blind_passed"]["upper_edge"], 0)
        expanded = next(s for s in candidates if s["grammar"] == [4, 1])
        self.assertEqual(expanded["blind_passed"]["upper_edge"], 64)
        self.assertEqual(expanded["blind_passed"]["axis"], 0)

    def test_replay_rejects_a_false_success_and_limits_remain(self):
        once = self.runs["once"][-1]
        replay = self.runs["replay"]
        self.assertEqual(once["probe_passed"], 213)
        repeated = next(s for s in replay if s["program"] == once["program"])
        self.assertEqual(repeated["failure"][0], 56)
        self.assertEqual(replay[-1]["probe_passed"], 246)
        self.assertEqual(sum(replay[-1]["blind_passed"].values()), 384)
        self.assertEqual(replay[-1]["blind_passed"]["tiny_output"], 0)
        for name in ("no_branch", "no_division"):
            self.assertIsNone(self.runs[name][-1]["program"])


if __name__ == "__main__":
    unittest.main()
