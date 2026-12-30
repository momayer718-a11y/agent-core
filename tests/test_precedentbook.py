import os
import shutil
import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from corework import journal
from corework.precedent import plan_id, review
from corework.precedentbook import MAX_CUTS, extend_book, inspect_book, open_book
from corework.precedentdemo import demo


class Book(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.parent = Path(temp.name)
        self.path = self.parent / "book"
        self.plan = demo("plan")
        self.file = self.path / "precedent.sqlite"
        self.first = demo("first")
        self.late = demo("late")
        self.opened = open_book(self.path, self.plan)
        self.pin = self.opened["checkpoint"]

    def start(self):
        return extend_book(self.path, self.pin, self.first, 130)["checkpoint"]

    def test_retry_prefix_and_replay(self):
        self.assertFalse(self.opened["replayed"])
        self.assertTrue(open_book(self.path, demo("plan"))["replayed"])
        self.assertIsNone(inspect_book(self.path)["view"])
        with self.assertRaises(ValueError):
            inspect_book(self.path, focus="I")
        first = self.start()
        old = inspect_book(self.path, check=first, focus="I")
        last = extend_book(self.path, first, self.late, 131)
        self.assertEqual(inspect_book(self.path, cut=130, focus="I", check=self.pin), old)
        self.assertEqual(old["view"], review(demo("case"), 130, focus="I"))
        current = inspect_book(self.path, check=first, expect=plan_id(self.plan))
        self.assertEqual(current["seq"], 3)
        self.assertEqual(current["view"], review(demo("case"), 131))
        self.assertEqual(current["checkpoint"], last["checkpoint"])
        retry = extend_book(self.path, self.pin, self.first, 130)
        self.assertTrue(retry["replayed"])
        self.assertEqual(retry["checkpoint"], first)
        self.assertEqual(inspect_book(self.path), current)
        with self.assertRaises(ValueError):
            inspect_book(self.path, check=last["checkpoint"], cut=130)

    def test_foreign_pin_and_plan(self):
        other = open_book(self.parent / "other", self.plan)["checkpoint"]
        self.assertNotEqual(other, self.pin)
        for key in [None, False, "A", other, "0" * 64]:
            with self.assertRaises(ValueError):
                extend_book(self.path, key, self.first, 130)
        with self.assertRaises(ValueError):
            inspect_book(self.path, check=other)
        with self.assertRaises(ValueError):
            inspect_book(self.path, expect=other)
        with self.assertRaises(ValueError):
            inspect_book(self.path, cut=1)
        with self.assertRaises(ValueError):
            open_book(self.path, {**self.plan, "base": 3})

    def test_conflicting_retry(self):
        pin = self.start()
        for at, events, cut in [
            (self.pin, self.first[:-1], 130),
            (pin, self.first, 130),
            (self.pin, self.late, 131),
            (pin, self.first, 132),
            (pin, [], 129),
        ]:
            with self.assertRaises(ValueError):
                extend_book(self.path, at, events, cut)
        self.assertEqual(inspect_book(self.path)["checkpoint"], pin)

    def test_not_an_event_array(self):
        for v in [None, False, (), [{}], {"events": []}]:
            with self.assertRaises(ValueError):
                extend_book(self.path, self.pin, v, 1)

    def test_failed_batch_is_atomic(self):
        first = self.start()
        bad = self.late + [self.late[0]]
        with self.assertRaises(ValueError):
            extend_book(self.path, first, bad, 131)
        self.assertEqual(inspect_book(self.path)["seq"], 2)
        self.assertFalse(extend_book(self.path, first, self.late, 131)["replayed"])

    def test_out_of_window(self):
        for before in [0, False, max(r["seen"] for r in self.first), 1 << 63]:
            with self.assertRaises(ValueError):
                extend_book(self.path, self.pin, self.first, before)
        pin = extend_book(self.path, self.pin, [], 1)["checkpoint"]
        with self.assertRaises(ValueError):
            extend_book(
                self.path,
                pin,
                [
                    {
                        "id": "F",
                        "kind": "cue",
                        "column": "stock",
                        "value": 0,
                        "seen": 0,
                        "known": 0,
                    }
                ],
                2,
            )

    def test_wrong_location(self):
        bad = self.parent / "unused"
        bad.mkdir()
        with self.assertRaises(ValueError):
            extend_book(bad, self.pin, [], 1)
        with self.assertRaises(ValueError):
            inspect_book(bad)
        (bad / "other").touch()
        with self.assertRaises(ValueError):
            open_book(bad, self.plan)
        sym = self.parent / "alias"
        sym.symlink_to(self.path, target_is_directory=True)
        with self.assertRaises(ValueError):
            inspect_book(sym)
        os.link(self.file, self.parent / "second")
        with self.assertRaises(ValueError):
            inspect_book(self.path)

    def test_interrupted_return(self):
        save = journal.append

        def interruption(*args):
            save(*args)
            raise OSError("response lost")

        with (
            patch.object(journal, "append", side_effect=interruption),
            self.assertRaises(OSError),
        ):
            self.start()
        self.assertTrue(extend_book(self.path, self.pin, self.first, 130)["replayed"])
        self.assertEqual(inspect_book(self.path)["seq"], 2)

    def test_competing_views(self):
        from corework.precedentbook import _Book

        a, b = _Book(self.file), _Book(self.file)
        a.append(self.pin, {"op": "cut", "before": 130, "events": self.first})
        with self.assertRaises(journal.Conflict):
            b.append(self.pin, {"op": "cut", "before": 129, "events": []})
        self.assertEqual(inspect_book(self.path)["seq"], 2)

    def test_damage_after_selected_cut(self):
        first = self.start()
        extend_book(self.path, first, self.late, 131)
        con = sqlite3.connect(self.file)
        with con:
            con.execute("UPDATE corework_journal_v1 SET digest='broken' WHERE seq=3")
        con.close()
        with self.assertRaises(sqlite3.DatabaseError):
            inspect_book(self.path, cut=130, check=first)

    def test_earlier_backups_require_saved_pin(self):
        root = self.parent / "copy"
        shutil.copytree(self.path, root)
        first = self.start()
        self.assertEqual(inspect_book(root, check=self.pin)["seq"], 1)
        with self.assertRaises(ValueError):
            inspect_book(root, check=first)

    def test_limit(self):
        pin = self.pin
        for i in range(MAX_CUTS):
            pin = extend_book(self.path, pin, [], i + 1)["checkpoint"]
        with self.assertRaises(ValueError):
            extend_book(self.path, pin, [], MAX_CUTS + 1)
        self.assertEqual(inspect_book(self.path, check=pin)["seq"], MAX_CUTS + 1)

    def test_cross_batch_mismatch_ignored_by_neither_order(self):
        pin = self.start()
        pair = next(e for e in self.late if e["kind"] == "pair")
        for arm in pair["conditions"].values():
            arm["stock"]["a"][0] = 0
        with self.assertRaisesRegex(ValueError, "local cue"):
            extend_book(self.path, pin, self.late, 131)
        self.assertEqual(inspect_book(self.path)["seq"], 2)
