"""Local receipt semantics, replay limits, and independent audit."""

import shutil
import sqlite3
import tempfile
import unittest
from contextlib import closing
from pathlib import Path
from unittest.mock import patch

from corework import journal
from corework.tracebook import extend_trace, inspect_trace, open_trace
from tests.test_trace import event


class TraceBookTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.book = self.root / "book"
        self.rules = {"A": [0, 0], "B": [1, 2]}
        self.pin = open_trace(self.book, self.rules)["checkpoint"]
        self.first = [event("take", "q", 1), event("seal", "s", 1, "A")]

    def extend(self, prior, rows, n):
        return extend_trace(self.book, prior, rows, n)

    def test_no_choice_before_first_observation(self):
        old = inspect_trace(self.book, check=self.pin)
        self.assertIsNone(old["timeline"])
        self.assertIsNone(old["view"])
        self.assertEqual(old["seq"], 1)
        for key in (dict(cut=0), dict(focus="x")):
            with self.assertRaises(ValueError):
                inspect_trace(self.book, **key)
        newer = self.extend(self.pin, [], 1)
        fresh = inspect_trace(self.book)
        self.assertIsNone(fresh["timeline"])
        self.assertEqual(newer["summary"]["state"], "empty")
        self.assertEqual(newer["summary"]["sources"], [])

    def test_pending_hint_confirmation_and_loss_all_survive(self):
        first = self.extend(self.pin, self.first, 2)
        before = inspect_trace(self.book, focus="q")
        self.assertEqual(before["timeline"]["candidate_history"]["first"], 2)
        self.assertEqual(before["timeline"]["candidate_history"]["source"], "B")
        self.assertIsNone(before["timeline"]["first_complete_singleton"])
        second = self.extend(
            first["checkpoint"],
            [
                event("release", "r", 2, "B"),
                event("seal", "sb", 3, "B"),
                event("close", "c", 3),
            ],
            4,
        )
        self.assertEqual(second["summary"]["state"], "unique")
        last = self.extend(
            second["checkpoint"],
            [
                event("take", "q2", 4),
                event("release", "r2", 4, "A"),
                event("seal", "sa2", 6, "A"),
                event("seal", "sb2", 6, "B"),
                event("close", "c2", 6),
            ],
            7,
        )
        now = inspect_trace(self.book, check=self.pin)
        self.assertEqual(now["seq"], 4)
        self.assertEqual(now["checkpoint"], last["checkpoint"])
        self.assertEqual(now["timeline"]["first_complete_singleton"], 4)
        self.assertEqual(now["timeline"]["candidate_history"]["lost"], 7)
        self.assertTrue(now["view"]["mixed"]["feasible"])
        self.assertEqual(now["view"]["fixed"]["state"], "conflict")
        self.assertFalse(now["execution_authorized"])
        self.assertEqual(
            inspect_trace(self.book, cut=2, check=first["checkpoint"], focus="q"), before
        )
        with self.assertRaises(ValueError):
            inspect_trace(self.book, cut=2, check=second["checkpoint"])
        again = self.extend(self.pin, self.first, 2)
        self.assertEqual(again, {**first, "replayed": True})
        self.assertEqual(inspect_trace(self.book), now)

    def test_retries_are_exact_and_book_specific(self):
        different = open_trace(self.root / "other", self.rules)["checkpoint"]
        self.assertNotEqual(different, self.pin)
        self.assertTrue(
            open_trace(self.book, dict(reversed(list(self.rules.items()))))["replayed"]
        )
        with self.assertRaises(ValueError):
            open_trace(self.book, {"A": [0, 0]})
        first = self.extend(self.pin, self.first, 2)
        for prior, rows, n in [
            (different, self.first, 2),
            (self.pin, [], 2),
            (self.pin, [], 3),
            (first["checkpoint"], self.first, 2),
            (self.pin, self.first[::-1], 2),
            (first["checkpoint"], [event("take", "q3", 1)], 3),
            (first["checkpoint"], [event("take", "q3", 3)], 3),
            (first["checkpoint"], [event("release", "r", 1, "A", seen=2)], 3),
            (first["checkpoint"], [event("take", "q", 2)], 3),
            (first["checkpoint"], [event("release", "r", 2, "Z")], 3),
            (first["checkpoint"], [], 1),
            (first["checkpoint"], [], True),
        ]:
            with self.assertRaises(ValueError):
                self.extend(prior, rows, n)
        self.assertEqual(inspect_trace(self.book)["checkpoint"], first["checkpoint"])

    def test_independent_anchor_detects_valid_prefix_rollback(self):
        copy = self.root / "old"
        shutil.copytree(self.book, copy)
        newer = self.extend(self.pin, self.first, 2)
        self.assertEqual(inspect_trace(copy, check=self.pin)["seq"], 1)
        with self.assertRaises(ValueError):
            inspect_trace(copy, check=newer["checkpoint"])

    def test_partial_failure_then_lost_response(self):
        real = journal.append

        def committed(*args):
            real(*args)
            raise OSError("lost response")

        with patch.object(journal, "append", side_effect=OSError("interrupted")):
            with self.assertRaises(OSError):
                self.extend(self.pin, self.first, 2)
        self.assertEqual(inspect_trace(self.book)["seq"], 1)
        with patch.object(journal, "append", side_effect=committed):
            with self.assertRaises(OSError):
                self.extend(self.pin, self.first, 2)
        self.assertTrue(self.extend(self.pin, self.first, 2)["replayed"])
        self.assertEqual(inspect_trace(self.book)["seq"], 2)

    def test_changed_content_detected_even_with_fresh_journal_checksums(self):
        self.extend(self.pin, self.first, 2)
        path = self.book / "trace.sqlite"
        original = journal.read(path)
        fake = self.root / "invented"
        fake.mkdir()
        original[1]["event"]["result"]["sources"] = ["A"]
        for i, row in enumerate(original):
            journal.append(fake / "trace.sqlite", i, row["key"], row["event"])
        with self.assertRaises(ValueError):
            inspect_trace(fake, cut=2)
        with closing(sqlite3.connect(path)) as db:
            db.execute("UPDATE corework_journal_v1 SET event='{}' WHERE seq=2")
            db.commit()
        with self.assertRaises(journal.CorruptJournal):
            inspect_trace(self.book, check=self.pin)

    def test_reject_nonempty_directory_and_unrelated_database(self):
        mixed = self.root / "mixed"
        mixed.mkdir()
        (mixed / "data").touch()
        with self.assertRaises(ValueError):
            open_trace(mixed, self.rules)
        other = self.root / "another"
        other.mkdir()
        with closing(sqlite3.connect(other / "trace.sqlite")) as db:
            db.execute("CREATE TABLE unrelated(id INT)")
        with self.assertRaises(ValueError):
            open_trace(other, self.rules)

    def test_directory_and_db_aliases(self):
        alias = self.root / "alias"
        target = self.book / "trace.sqlite"
        try:
            alias.symlink_to(self.book, target_is_directory=True)
        except OSError:
            self.skipTest("no symlinks")
        with self.assertRaises(ValueError):
            inspect_trace(alias)
        copy = self.root / "copy"
        copy.mkdir()
        (copy / "trace.sqlite").symlink_to(target)
        with self.assertRaises(ValueError):
            inspect_trace(copy)
        link = self.root / "double"
        link.hardlink_to(target)
        with self.assertRaises(ValueError):
            inspect_trace(self.book)
