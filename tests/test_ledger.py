"""Old execution and new acceptance have independent denominators."""

import sqlite3
import unittest
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory

from agent_core import Store, sha
from corework.ledger import coverage


class LedgerCoverageTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.store = Store(self.root)
        self.spec = {"budget": 10, "concurrency": 4, "timeout": 30, "roles": {"read": "reader"}}
        self.store.create("b", self.spec)
        self.store.change("b", "start")

    def work(self, name, done=True):
        req = {"slot": name, "stage": "read", "page": 0, "revision": 1}
        attempt, _ = self.store.claim("b", self.spec, req, "local", 1)
        if done:
            self.store.settle(
                "b",
                attempt,
                {
                    "attempt": attempt,
                    "input": sha(req),
                    "output": 99,
                    "model": "local",
                    "input_tokens": 1,
                    "output_tokens": 1,
                    "cost": 1,
                },
            )

    def report(self, *names):
        return coverage(self.store.path, list(names), "b", "read")

    def test_pending_is_not_inventory(self):
        self.work("a")
        self.store.change("b", "finish")
        self.assertFalse(self.store.pending("b"))
        partial = self.report("a", "b")
        self.assertEqual(partial["missing"], ["b"])
        self.assertEqual(partial["batch_state"], "finished")
        self.assertFalse(partial["execution_covered"])
        full = self.report("a")
        self.assertTrue(full["execution_covered"])
        self.assertNotIn("verified", full)

    def test_unexpected_and_unknown(self):
        self.work("x")
        self.work("a", done=False)
        result = self.report("a")
        self.assertEqual(result["unexpected"], ["x"])
        self.assertEqual(result["unsettled"], ["a"])
        self.assertFalse(result["execution_covered"])

    def test_bad_receipt(self):
        self.work("a")
        with closing(sqlite3.connect(self.store.path)) as db:
            db.execute("UPDATE calls SET receipt='{}'")
            db.commit()
        self.assertEqual(self.report("a")["invalid"], ["a"])

    def test_old_ledger_is_read_only(self):
        self.work("x")
        before = self.store.path.read_bytes()
        self.report("x")
        self.assertEqual(self.store.path.read_bytes(), before)
        with self.assertRaises(ValueError):
            self.report("x", "x")
        with self.assertRaises(ValueError):
            coverage(self.root / "absent", ["a"], "b", "read")
        self.assertFalse((self.root / "absent").exists())
