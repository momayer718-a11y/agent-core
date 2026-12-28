import unittest
from tempfile import TemporaryDirectory

from agent_core import Halt, Store
from invention.methods import dune, oak

from .catalog import Catalog, Installed
from .relay import repair

FIND = Installed(oak, "solve", "edges", assumptions=("stable", "monotone"))
OTHER = Installed(dune, "solve", "edges", assumptions=("stable", "monotone"))
FIX = Installed(repair, "repair", "plans", ("edges",), ("positive",))
FULL = ("monotone", "stable", "positive")


def audit(p):
    def sensor(batch):
        return tuple("A" in s and "B" in s for s in batch)

    if p.provides == "edges":
        ok = [set(row) for row in p.run(("A", "B"), sensor)] == [{"A", "B"}]
    else:
        ok = p.run(("A", "B"), {"A": 2, "B": 1}, frozenset(), sensor) == [("B",)]
    return {"state": "passed" if ok else "failed", "checked": 1}


class ArchiveTest(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.store = Store(temp.name)
        self.lib = Catalog(self.store, (FIND, OTHER, FIX), "review-v1")
        self.base = self.lib.draft(FIND)
        self.root = self.lib.draft(FIX, [self.base])

    def reopen(self, **overrides):
        opts = {"installed": (FIND, OTHER, FIX), "examiner": "review-v1"}
        return Catalog(Store(self.store.root), **{**opts, **overrides})

    def bind(self, lib=None, key=None, facts=FULL, trace=None):
        return (lib or self.lib).resolve(
            key or self.root, interface="plans", facts=facts, trace=trace
        )

    def accept(self):
        self.lib.review(self.base, audit)
        self.lib.review(self.root, audit)

    def test_not_inheriting_success_or_assumptions(self):
        with self.assertRaises(Halt):
            self.lib.draft(FIX, [])
        with self.assertRaises(Halt):
            self.lib.draft(FIX, [self.root])
        with self.assertRaises(Halt):
            self.lib.review(self.root, audit)
        with self.assertRaises(Halt):
            self.lib.review(self.base, lambda p: {"state": "passed", "checked": 0})
        self.lib.review(self.base, audit)
        with self.assertRaises(Halt):
            self.bind()
        self.lib.review(self.root, audit)
        with self.assertRaises(Halt):
            self.bind(facts=("positive", "stable"))
        with self.assertRaises(Halt):
            self.lib.review(self.root, lambda p: {"state": "passed", "checked": 9})
        trace = []
        plan = self.bind(self.reopen(), trace=trace)
        self.assertEqual(plan.chain, (self.base, self.root))
        self.assertEqual(audit(plan)["state"], "passed")
        self.assertEqual(trace, [self.root, self.base])

    def test_changed_ancestor_is_a_different_capability(self):
        self.accept()
        other = self.lib.draft(OTHER)
        self.lib.review(other, audit)
        alt = self.lib.draft(FIX, [other])
        self.assertNotEqual(alt, self.root)
        with self.assertRaises(Halt):
            self.bind(key=alt)
        self.lib.review(alt, audit)
        stale = self.bind()
        new = self.reopen()
        new.withdraw(self.base, "bad scope")
        with self.assertRaises(Halt):
            audit(stale)
        with self.assertRaises(Halt):
            self.bind()
        self.assertEqual(audit(self.bind(key=alt))["state"], "passed")
        self.assertEqual(self.lib.draft(FIND), self.base)
        with self.assertRaises(Halt):
            self.lib.review(self.base, audit)

    def test_withdraw_during_examination_or_use(self):
        self.lib.review(self.base, audit)

        def withdraw(p):
            self.reopen().withdraw(self.base, "superseded")
            return audit(p)

        with self.assertRaises(Halt):
            self.lib.review(self.root, withdraw)
        with self.assertRaises(Halt):
            self.bind()

    def test_withdraw_during_live_run(self):
        self.accept()

        def sensor(batch):
            self.reopen().withdraw(self.base, "bad scope")
            return tuple(False for _ in batch)

        with self.assertRaises(Halt):
            self.bind().run(("A",), {"A": 1}, frozenset(), sensor)

    def test_unavailable_version_and_corrupt_storage(self):
        self.accept()
        with self.assertRaises(Halt):
            self.bind(self.reopen(examiner="review-v2"))
        with self.assertRaises(Halt):
            self.bind(self.reopen(installed=[OTHER, FIX]))
        with self.store.tx() as db:
            db.execute("UPDATE capabilities SET recipe='{}' WHERE id=?", (self.base,))
        with self.assertRaises(Halt):
            self.bind()
