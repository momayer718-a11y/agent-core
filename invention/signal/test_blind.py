from unittest import TestCase

from . import forge, wave, wave_v2
from .arena import LAWS, cases, judge
from .blind import independent, regression
from .crossgrade import check
from .diagnosis import run
from .other import answer, bank, truth
from .plan import archive
from .route import collect


class Blind(TestCase):
    def test_heldout_totals_are_not_a_claim_of_general_success(self):
        result = independent()
        self.assertEqual(result["n"], 2688)
        self.assertEqual(
            result["totals"]["tree"], {"right": 19588, "unknown": 1335, "wrong": 581}
        )
        self.assertEqual(result["totals"]["greedy"], result["totals"]["tree"])
        self.assertEqual(
            result["totals"]["wave-room"], {"right": 21107, "wrong": 397, "unknown": 0}
        )
        self.assertEqual(result["worlds"]["W06"]["tree"]["wrong"], 293)
        self.assertEqual(result["worlds"]["W07"]["wave-room"]["wrong"], 230)
        self.assertEqual(result["worlds"]["W08"]["wave-room"]["wrong"], 167)
        for programs in result["worlds"].values():
            for name, row in programs.items():
                self.assertLessEqual(row["calls"], 26 if name.endswith("-room") else 24)
                self.assertEqual(
                    sum(row[k] for k in ("right", "wrong", "unknown")), 2688
                )

    def test_observations_under_permutation(self):
        for t, f in cases()[::29]:
            swapped = t[0], t[1][::-1]
            for law in LAWS:
                self.assertIs(check(t, f, law), judge(swapped, f[::-1], law))

    def test_reading_limit_and_missing_idea(self):
        result = run()
        self.assertEqual(result["counting_minimum_errors"], 64)
        self.assertEqual(len(result["shared_obstruction"]["validity_evidence"]), 5)
        self.assertEqual(
            (result["veto_errors"], result["time_sensitive_errors"]), (0, 0)
        )

    def test_synthesis_and_no_teacher(self):
        r = regression()
        self.assertEqual(
            r["totals"]["tree"], {"right": 64856, "wrong": 0, "unknown": 594}
        )
        self.assertEqual(r["totals"]["random"]["unknown"], 12565)
        p, path = forge.learn(archive(), lambda t, f: None)
        self.assertIsNone(p)
        self.assertEqual(path["reason"], "service")

    def test_choosing_a_new_method_can_erase_order(self):
        rows = bank()
        outcomes = {}
        for mode in ("old", "new", "fixed", "room"):
            apply, _info = collect(
                archive(), set(rows), "ordering", wave, wave_v2, mode
            )
            outcomes[mode] = sum(
                apply(t, f) is not truth(t, f, "ordering") for t, f in rows
            )
        self.assertEqual(outcomes, {"old": 0, "new": 923, "fixed": 0, "room": 0})
        self.assertTrue(
            all(answer(t, f, "ordering") == truth(t, f, "ordering") for t, f in rows)
        )
