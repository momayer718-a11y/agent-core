"""Checks for the frozen executable, transfer failures and observability."""

import json
import unittest

from invention.signal import aggregate, plan

from . import learner, study


class RetentionTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.report = study.run()

    def test_source_and_transport(self):
        memories, source = study.freeze()
        self.assertEqual(memories["scratch"], "{}")
        self.assertEqual(set(json.loads(memories["recheck"])), {"recheck"})
        program, _ = aggregate.admit(source["expression"])
        table = json.loads(memories["copy"])["whole"]
        for xs, i in zip(study.ROWS, study.COLUMNS, strict=True):
            expected = program(tuple(plan.BITS[x] for x in xs))
            self.assertEqual(expected, bool(table & (1 << i)))
        self.assertEqual(len(set(study.COLUMNS)), len(learner.PROFILES))

    def test_local_repair_can_do_worse(self):
        trials = self.report["trials"]
        results = trials["relocate"]
        for name, errors in {"parts": 768, "copy": 384, "priority": 0}.items():
            end = results[name]["scores"]["end"]
            self.assertEqual(
                (end["wrong"], end["unknown"], end["left"]), (errors, 0, 1)
            )
        self.assertEqual(trials["regroup"]["parts"]["scores"]["end"]["right"], 32768)
        self.assertEqual(trials["regroup"]["stale"]["scores"]["end"]["wrong"], 768)

    def test_unanimous_challenge(self):
        memories, _ = study.freeze()
        parts = json.loads(memories["parts"])["parts"]
        question = [16, 24]  # Only the template flag differs.
        bit = 1 << learner.column(question)
        self.assertTrue(all(not (p & bit) for p in learner.language(parts)))
        self.assertTrue(study.desk(question, "relocate"))
        _, log = study.train(memories["priority"], "relocate")
        self.assertEqual(log[5], (question, True))
        remaining = learner.language(parts)
        for xs, y in log[:5]:
            remaining = {
                p for p in remaining if bool(p & (1 << learner.column(xs))) == y
            }
        self.assertTrue(remaining)

    def test_all_targets(self):
        stats = self.report["within_language"]
        for name in ("scratch", "priority", "recheck"):
            self.assertEqual(stats[name]["exact"], 770)
        self.assertEqual(stats["parts"]["wrong_unique"], 753)
        self.assertEqual(stats["stale"]["wrong_unique"], 756)

    def test_hidden_changes(self):
        changes = self.report["silent_changes"]["by_changed_bit"].values()
        self.assertTrue(all(c["changed"] == c["all_wrong"] > 0 for c in changes))
        for method, hits in (("repeat", 0), ("witness_edit", 1), ("rotate", 5)):
            self.assertEqual(
                sum(c["detected_of_32"][method] > 0 for c in changes), hits
            )

    def test_stamp_withdrawn(self):
        results = self.report["stamp_withdrawn"]
        self.assertEqual(results["forced_error_floor"], 256)
        self.assertEqual(results["default_false"]["wrong"], 1792)
        strict = results["complete_only_if_unanimous"]
        self.assertEqual((strict["wrong"], strict["unknown"]), (0, 2048))
