import unittest
from dataclasses import replace

from discovery import budget, crashes, handoff, revalidate
from discovery.brief import demo
from discovery.handoff import DOMAINS


class Contract(unittest.TestCase):
    def test_completeness(self):
        for d in DOMAINS:
            examples = demo(d)
            self.assertEqual(
                [b.inspect()["action"] for b in examples],
                [
                    "collect",
                    "inspect_proposal",
                    "recheck",
                    "request_grant",
                    "reconcile",
                    "inspect_receipt",
                ],
            )
            self.assertTrue(all(not x.inspect()["write_enabled"] for x in examples))
            with self.assertRaises(ValueError):
                replace(examples[0], required=())

    def test_drift_and_reassignment(self):
        signed = demo("patch")[1]
        for field in ("work_id", "revision", "scope", "rules", "content_digest"):
            self.assertEqual(
                replace(signed, **{field: "different"}).inspect()["action"], "recheck"
            )
        self.assertEqual(
            replace(signed, owner="new").inspect()["action"], "request_grant"
        )
        self.assertEqual(replace(signed, owner="").inspect()["action"], "assign")
        self.assertEqual(
            replace(signed, scope="new", budget=0).inspect()["action"], "request_budget"
        )

    def test_dispute_blocks_acceptance(self):
        c = demo("catalog")[1]
        bad = replace(c, findings=c.findings + ((c.required[0], c.binding, "fail"),))
        self.assertFalse(bad.inspect()["checks_complete"])
        self.assertEqual(bad.inspect()["action"], "repair")

    def test_receipt_binding(self):
        case = demo("kits")[-1]
        for obj in [
            replace(case, attempt="wrong"),
            replace(case, content_digest="other"),
            replace(case, receipt=None, owner=""),
        ]:
            self.assertEqual(obj.inspect()["action"], "reconcile")

    def test_minimum_reads(self):
        rows = handoff.cases()
        self.assertEqual(len(rows), 648)
        self.assertEqual(handoff.ambiguity(rows, handoff.ask)["best_errors"], 0)
        self.assertEqual(
            sum(len(handoff.ask(r)) for r in rows), handoff.minimal_tree(rows)[0]
        )
        self.assertTrue(all(v > 0 for v in handoff.study()["without_one"].values()))

    def test_crash_windows(self):
        res = crashes.study()
        self.assertEqual(res["appended/retry"]["effects"], 2)
        self.assertEqual(res["claimed/lookup"]["held"], 4)
        self.assertEqual(res["appended/lookup"]["used"], 2)
        for point in crashes.POINTS:
            self.assertEqual(
                res[point + "/idempotent"],
                {"state": "finished", "effects": 1, "held": 0, "used": 2},
            )


class Changes(unittest.TestCase):
    def test_known_answers(self):
        for d in DOMAINS:
            for i in range(10):
                a, b, _ = revalidate.fixture(d, i)
                self.assertTrue(
                    all(
                        revalidate.evaluate(d, k, a.__getitem__)
                        for k in revalidate.CHECKS
                    )
                )
                self.assertEqual(
                    all(
                        revalidate.evaluate(d, k, b.__getitem__)
                        for k in revalidate.CHECKS
                    ),
                    i in (0, 1, 2, 4),
                )

    def test_full_vs_reopen(self):
        for results in (revalidate.study(30)["total"], revalidate.crossover(100)):
            for k in ("reads", "declared", "guarded"):
                self.assertEqual(results[k]["wrong_conditions"], 0)
                self.assertLess(results[k]["calls"], results["recheck"]["calls"])
            self.assertGreater(results["ambient"]["wrong_pass"], 0)
            self.assertEqual(results["omission"], results["ambient"])

    def test_equal_spend(self):
        rows = budget.jobs(n=100)
        for policy in ("pooled", "smallest", "protected", "full"):
            result = budget.run(rows, len(rows), policy)
            self.assertEqual(result["spent"], len(rows))
            self.assertEqual(result["unsafe"], 0)
            self.assertEqual(
                result["pass"] + result["reject"] + result["wait"], len(rows)
            )
        self.assertLess(
            budget.run(rows, len(rows), "protected")["compound_waiting"],
            budget.run(rows, len(rows), "smallest")["compound_waiting"],
        )


class DocumentTrial(unittest.TestCase):
    def test_document_replay(self):
        from discovery.document import check

        rules = {"count": ["3,000"], "stage": ["review"]}
        snapshot = {"content": "3,000 review", "document_id": "a", "revision_id": 1}
        b = check(snapshot, rules)
        self.assertEqual(b.inspect()["action"], "request_grant")
        self.assertEqual(replace(b, revision="2").inspect()["action"], "recheck")
        self.assertEqual(
            check({**snapshot, "content": "review"}, rules).inspect()["failed"],
            ["count"],
        )
        with self.assertRaises(ValueError):
            check(snapshot, {"empty": []})

    def test_negation_cannot_be_certified_by_anchors(self):
        from discovery.document import check, review

        rules = {"mentions": ["approval", "release"]}
        for content in (
            "Require approval before release.",
            "Do not require approval before release.",
        ):
            b = check(
                {"content": content, "document_id": "doc", "revision_id": 1}, rules
            )
            report = review(b)
            self.assertTrue(report["anchor_check_complete"])
            self.assertEqual(report["next"], "independent_content_review")
            self.assertFalse(report["accepted"])
            self.assertFalse(report["write_enabled"])
