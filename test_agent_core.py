import sqlite3
import unittest
from concurrent.futures import ThreadPoolExecutor
from tempfile import TemporaryDirectory
from unittest.mock import patch

from agent_core import Halt, Store
from demo import REQUEST, SPEC, work


class LedgerTests(unittest.TestCase):
    def setUp(self):
        root = TemporaryDirectory()
        self.addCleanup(root.cleanup)
        self.db = Store(root.name)
        self.db.create("b", SPEC)
        self.db.change("b", "start")

    def claim(self, r=REQUEST, model="local", reserve=4):
        return self.db.claim("b", SPEC, r, model, reserve)[0]

    def test_race(self):
        def compete(_):
            try:
                return self.claim()
            except Halt:
                return None

        with ThreadPoolExecutor(8) as pool:
            self.assertEqual(sum(bool(x) for x in pool.map(compete, range(16))), 1)
        self.assertEqual(self.db.get("b")["held"], 4)

    def test_limit(self):
        self.claim()
        self.claim(dict(REQUEST, page=1))
        with self.assertRaises(Halt):
            self.claim(dict(REQUEST, page=2), reserve=1)

    def test_budget(self):
        a = self.claim(reserve=7)
        self.assertIsNone(self.claim(dict(REQUEST, page=1)))
        self.assertEqual(self.db.get("b")["state"], "paused")
        self.db.settle("b", a, work(a, REQUEST))
        self.db.change("b", "resume")
        self.assertTrue(self.claim(dict(REQUEST, page=1), reserve=8))

    def test_timeout(self):
        a = self.claim()
        with patch(
            "agent_core.time.time", return_value=self.db.pending("b")[0]["deadline"]
        ):
            self.assertEqual(self.db.sweep("b"), 1)
        self.assertEqual(self.db.get("b")["held"], 4)
        for action in ("resume", "cancel"):
            with self.assertRaises(ValueError):
                self.db.change("b", action)
        with self.assertRaises(ValueError):
            self.db.settle("b", a, work(a, REQUEST))
        self.db.settle("b", a, work(a, REQUEST), reconcile=True)
        self.db.change("b", "resume")
        self.assertEqual(self.db.pending("b"), [])

    def test_binding_and_restart(self):
        a = self.claim()
        body = work(a, REQUEST)
        for change in (
            {"input": "x"},
            {"model": "other"},
            {"cost": 5},
            {"attempt": "x"},
            {"output": None},
        ):
            with self.assertRaises(ValueError):
                self.db.settle("b", a, dict(body, **change))
        self.assertTrue(self.db.settle("b", a, body))
        self.db = Store(self.db.root)
        self.assertFalse(self.db.settle("b", a, body))
        self.assertEqual(self.db.claim("b", SPEC, REQUEST, "local", 4), (None, 3))
        self.assertEqual(self.db.get("b")["used"], 2)
        self.assertEqual(self.db.get("b")["held"], 0)
        with self.assertRaises(ValueError):
            self.db.settle("b", a, dict(body, output=10))
        with self.assertRaises(ValueError):
            self.claim(dict(REQUEST, text="changed"))

    def test_provider_replay(self):
        for page in range(2):
            r = dict(REQUEST, page=page)
            a = self.claim(r, "example")
            receipt = dict(
                work(a, r), model="example", provider_id="same", raw_digest="a" * 64
            )
            if page == 0:
                self.db.settle("b", a, receipt)
            else:
                with self.assertRaises(sqlite3.IntegrityError):
                    self.db.settle("b", a, receipt)
        self.assertEqual(self.db.get("b")["held"], 4)

    def test_scope_and_close(self):
        with self.assertRaises(ValueError):
            self.db.create("b", dict(SPEC, budget=20))
        self.db.change("b", "finish")
        with self.assertRaises(Halt):
            self.claim()
