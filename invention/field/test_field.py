from unittest import TestCase

from . import study, transfer
from .environment import setup, valid
from .newdesk import RULES, adjudicate, corpus


class FirstAttempt(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.result = study.run()

    def test_first_study_and_missing_manager(self):
        self.assertEqual(self.result["counts"], [40, 428, 328])
        runs = self.result["runs"]
        for i in range(4):
            for name in ("chalk", "silk"):
                self.assertEqual(runs[f"present-{i}"][name]["held"]["right"], 428)
                self.assertEqual(
                    runs[f"absent-{i}"][name]["held"],
                    {"right": 292, "wrong": 0, "unknown": 136},
                )
        for row in runs.values():
            for n in ("chalk", "silk"):
                self.assertLessEqual(row[n]["questions"], 16)
                self.assertEqual(row[n]["test_ticket_overlap"], 0)

    def test_correlated_errors(self):
        result = self.result["runs"]["present-4"]
        self.assertEqual(result["consensus"]["held"]["wrong"], 12)
        self.assertEqual(result["consensus"]["new"]["wrong"], 6)
        self.assertEqual(result["chalk"]["held"]["unknown"], 174)

    def test_history_is_not_an_authority_for_all_future_rows(self):
        history, held, new = setup()
        self.assertTrue(all(valid(x) for x in held + new))
        self.assertFalse(valid((1, (("C", 1), ("A", 0)))))
        self.assertFalse(valid((1, (("C", True),))))
        rows = corpus()
        self.assertEqual(tuple(map(len, rows)), (40, 756, 956))
        self.assertEqual(len(RULES), 26)
        self.assertTrue(all(adjudicate(x, w) == y for w in RULES for x, y in history))
        self.assertTrue(
            any(
                adjudicate(x, (2, False)) != adjudicate(x, ("second", False))
                for x in rows[2]
            )
        )


class Transfer(TestCase):
    def test_revision_retains_and_transfers(self):
        scenarios = transfer.run()["by_family"]
        q = scenarios["exposed"]["fresh"]
        self.assertEqual((q["chalk2"]["right"], q["silk2"]["right"]), (956, 956))
        self.assertEqual(q["mirror"]["wrong"], 8)
        self.assertEqual(scenarios["count"]["fresh"]["silk2"]["wrong"], 496)
        self.assertEqual(scenarios["ordinary"]["fresh"]["silk2"]["new_unknown"], 6)
        for row in scenarios.values():
            self.assertEqual(row["fresh"]["chalk2"]["right"], 956 * row["rules"])
