import unittest
from dataclasses import replace
from tempfile import TemporaryDirectory

from agent_core import Store
from research.experiments import (
    SIZE,
    bounds,
    catalog,
    matches,
    propose,
    repair,
    score,
    search,
)
from research.host import Comparison, LocalStudy, Synthesis
from research.stress import omit_one, panel, revoke


class ContrastTests(unittest.TestCase):
    def test_sufficient_statistic_preserves_each_decision(self):
        for t in range(1, SIZE + 1):
            whole, compact = (repair(t, p) for p in ("history", "bounds"))
            self.assertEqual(compact.result, "verified")
            self.assertEqual(
                [x.output for x in whole.exchanges],
                [x.output for x in compact.exchanges],
            )
            for x in compact.exchanges[:-1]:
                a, b = x.observation["after"]
                lo, hi = x.observation["before"]
                self.assertTrue(a <= t <= b)
                self.assertLess(b - a, hi - lo)
        with self.assertRaises(ValueError):
            bounds([(5, False), (5, True)])

    def test_retractions_require_source_evidence(self):
        # Old x=64 failed, later x=80 failed. Withdrawing x=80 must preserve x=64.
        self.assertEqual(bounds([(64, False), (80, False), (95, True)]), (81, 95))
        self.assertEqual(bounds([(64, False), (95, True)]), (65, 95))
        self.assertNotEqual(bounds([(95, True)]), (65, 95))
        self.assertGreater(revoke()["forgot_backup"], 0)

    def test_interventions(self):
        stats = omit_one(len)
        self.assertEqual(stats["interventions"], 649)
        self.assertEqual(stats["later"] + stats["deadline_lost"], 649)

    def test_same_input_can_explore(self):
        for policy, n in (("repeat", 1), ("explore", 8), ("last", 22)):
            count = sum(
                repair(t, policy).result == "verified" for t in range(1, SIZE + 1)
            )
            self.assertEqual(count, n)

    def test_data_access_controls(self):
        for i in range(100):
            c = catalog(i)
            for policy in ("pages", "full", "history"):
                trial = search(c, policy)
                self.assertEqual(trial.result, "duplicate" if c.duplicate else "clear")
                self.assertFalse(score(c, trial).get("missed"))
            # Scoring labels are never part of the worker input.
            self.assertEqual(
                search(c, "pages"),
                search(replace(c, duplicate=not c.duplicate), "pages"),
            )
            self.assertEqual(search(c, "repeat_top").result, search(c, "top").result)
            self.assertNotEqual(
                search(catalog(i, missing=True), "pages").result, "clear"
            )

    def test_untrusted_data_cannot_issue_witness(self):
        c = catalog(0)
        fake = replace(c, rows=((0, c.query),) * 32)
        self.assertEqual(search(fake, "pages").result, "pending")
        altered = replace(c, rows=((c.rows[0][0], "forged"),) + c.rows[1:])
        self.assertEqual(search(altered, "pages").result, "pending")

    def test_panel_reversals_and_shared_errors(self):
        shared = panel(len, common=1)
        independent = panel(len, common=0)
        self.assertEqual(shared["wrong_5"], shared["wrong_1"])
        self.assertEqual(shared["units_5"], independent["units_5"])
        self.assertEqual(
            independent["wrong_5"],
            independent["wrong_1"]
            - independent["corrected_5"]
            + independent["regressed_5"],
        )
        self.assertGreater(independent["regressed_5"], 0)


class ReplayTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.db = Store(tmp.name)

    def test_restart_between_every_exchange(self):
        for i in range(7):
            session = LocalStudy(Store(self.db.root), "x", Synthesis(93))
            self.assertEqual(session.step(propose), "accepted" if i == 6 else "open")
        before = self.db.get("x")["used"]
        self.assertEqual(
            session.step(lambda _: self.fail("already verified")), "accepted"
        )
        self.assertEqual(before, self.db.get("x")["used"])
        self.assertEqual(sum(e["cost"] for e in session.view()[1]), before)
        with self.assertRaises(ValueError):
            LocalStudy(self.db, "x", Synthesis(94))

    def test_ledger_finish_is_not_acceptance(self):
        study = LocalStudy(self.db, "x", Synthesis(3))
        self.db.change("x", "finish")
        self.assertEqual(study.view()[0], "execution_finished")

    def test_budget_stops_before_worker(self):
        study = LocalStudy(self.db, "x", Synthesis(7), budget=1)
        self.assertEqual(
            study.step(lambda _: self.fail("dispatched")), "execution_paused"
        )
        self.assertEqual(self.db.get("x")["used"], 0)

    def test_wrong_answer_is_still_charged(self):
        study = LocalStudy(self.db, "x", Synthesis(93))
        self.assertEqual(study.step(lambda _: 0), "review")
        self.assertGreater(self.db.get("x")["used"], 0)
        with self.db.tx() as db:
            db.execute("UPDATE calls SET digest='changed'")
        with self.assertRaises(ValueError):
            study.view()

    def test_pending_attempt_blocks_dispatch(self):
        study = LocalStudy(self.db, "x", Synthesis(93))

        def fail(_):
            raise TimeoutError

        with self.assertRaises(TimeoutError):
            study.step(fail)
        self.assertEqual(study.step(lambda _: self.fail("duplicate")), "unsettled")
        self.assertGreater(self.db.get("x")["held"], 0)

    def test_comparison_and_changed_snapshot(self):
        for i, missing, expected in (
            (1, False, "clear"),
            (1, True, "review"),
            (0, False, "duplicate"),
        ):
            c = catalog(i, missing=missing)
            problem = Comparison(c.query, c.rows, c.expected, c.digests)
            name = f"x{i}{missing}"
            session = LocalStudy(self.db, name, problem)
            for _ in range(4):
                state = session.step(lambda ctx: matches(ctx["query"], ctx["rows"]))
                if state != "open":
                    break
            self.assertEqual(state, expected)
            with self.assertRaises(ValueError):
                LocalStudy(
                    self.db, name, replace(problem, digests=tuple(reversed(c.digests)))
                )

    def test_reject_false_negative(self):
        c = catalog(5)
        session = LocalStudy(
            self.db, "x", Comparison(c.query, c.rows, c.expected, c.digests)
        )
        for _ in range(4):
            state = session.step(lambda _: [])
        self.assertEqual(state, "review")
