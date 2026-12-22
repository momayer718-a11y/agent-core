"""Cross-job authorization and real receipt checks on the SQLite path."""

import unittest
from dataclasses import asdict, replace
from tempfile import TemporaryDirectory

from agent_core import Halt, Store, sha

from . import live, paths, schedule_truth


class LiveTest(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.store = Store(temp.name)
        self.lib = live.library(self.store)
        self.ids = live.seed(self.lib)
        self.world = paths.twins()[0]
        self.root = self.ids["schedule"]
        self.permit = live.Permit(
            "listener", sha(asdict(self.world)), self.root, "schedule"
        )

    def attempt(
        self, *, key=None, scene=None, user="listener", batch="first", probe=None
    ):
        return live.execute(
            self.lib,
            batch,
            user,
            scene or self.world,
            key or self.root,
            "schedule",
            lambda _: self.permit,
            probe=probe,
        )

    def test_reopen_and_fresh_identity(self):
        result = self.attempt()
        self.assertEqual(result["physical"], result["spent"])
        self.assertEqual(result["held"], 0)
        self.assertIn(self.ids["find"], result["invocations"])
        self.assertEqual(result["answer"], schedule_truth.score(self.world))
        self.lib = live.library(Store(self.store.root))
        again = self.attempt()
        self.assertEqual(again, {**result, "physical": 0})
        with self.assertRaises(Halt):
            self.attempt(user="other", batch="p")
        with self.assertRaises(Halt):
            self.attempt(scene=paths.twins()[1], batch="q")
        with self.assertRaises(Halt):
            self.attempt(key=self.ids["alternative"], batch="r")
        self.permit = replace(self.permit, worker="other")
        with self.assertRaises(ValueError):
            self.attempt(user="other")
        self.assertGreater(self.attempt(user="other", batch="p")["physical"], 0)

    def test_denied_and_wrong_assumptions(self):
        self.permit = replace(
            self.permit, facts=("positive", "stable", "all-ties", "empty-safe")
        )
        with self.assertRaises(Halt):
            self.attempt()
        self.permit = None
        with self.assertRaises(Halt):
            self.attempt()
        with self.store.tx() as db:
            self.assertEqual(db.execute("select count(*) from calls").fetchone()[0], 0)

    def test_mid_read_withdrawal_keeps_receipt(self):
        def interrupt():
            self.lib.withdraw(self.ids["find"], "counterexample")

        with self.assertRaises(Halt):
            self.attempt(probe=interrupt)
        self.assertGreater(self.store.get("first")["used"], 0)
        self.assertEqual(self.store.pending("first"), [])
        with self.assertRaises(Halt):
            self.attempt()
        with self.store.tx() as db:
            row = db.execute(
                "select count(*) from calls where stage='verify'"
            ).fetchone()
            self.assertEqual(row[0], 0)
        self.permit = replace(self.permit, root=self.ids["alternative"])
        self.assertEqual(
            self.attempt(key=self.permit.root, batch="other")["verdict"], "proved"
        )

    def test_permit_changes_on_first_read(self):
        def revoke():
            self.permit = None

        with self.assertRaises(Halt):
            self.attempt(probe=revoke)
        self.assertGreater(self.store.get("first")["used"], 0)
        self.assertEqual(self.store.get("first")["held"], 0)
        self.assertEqual(self.store.pending("first"), [])

    def test_no_replay_after_withdrawal(self):
        self.attempt()
        self.lib.withdraw(self.ids["fix"], "revoked")
        with self.assertRaises(Halt):
            self.attempt()

    def test_allowance_bounds_observation(self):
        self.permit = replace(self.permit, limit=1)
        with self.assertRaises(Halt):
            self.attempt()
        self.assertLessEqual(self.store.get("first")["used"], 1)
        self.assertEqual(self.store.get("first")["state"], "paused")
