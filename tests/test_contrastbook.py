import shutil
import sqlite3
import tempfile
import unittest
from contextlib import closing
from copy import deepcopy
from pathlib import Path
from unittest.mock import patch

from corework import contrastbook as b
from corework import journal
from corework.contrastdemo import example
from corework.tracebook import open_trace


class ContrastBook(unittest.TestCase):
    def setUp(self):
        root = tempfile.TemporaryDirectory()
        self.addCleanup(root.cleanup)
        self.root = Path(root.name)
        self.p = self.root / "paired"
        self.m = example()
        self.e = self.m.pop("events")
        self.start = b.open_contrast(self.p, self.m)
        self.h = self.start["checkpoint"]

    def add(self):
        self.a = b.extend_contrast(self.p, self.h, self.e[:-1], 65)
        self.l = b.extend_contrast(self.p, self.a["checkpoint"], self.e[-1:], 66)

    def test_retry_and_cuts(self):
        self.add()
        last = b.inspect_contrast(self.p, check=self.l["checkpoint"])
        self.assertEqual(last["seq"], 3)
        self.assertTrue(last["view"]["complete"])
        earlier = b.inspect_contrast(self.p, check=self.h, cut=65)
        self.assertEqual(earlier["seq"], 2)
        self.assertIsNone(earlier["view"]["sides"]["A"]["local"]["first"])
        self.assertEqual(len(earlier["cuts"]), 1)
        self.assertEqual(b.open_contrast(self.p, self.m), {**self.start, "replayed": True})
        self.assertEqual(
            b.extend_contrast(self.p, self.h, self.e[:-1], 65), {**self.a, "replayed": True}
        )
        self.assertEqual(b.inspect_contrast(self.p), last)

    def test_conflicts(self):
        self.add()
        old = b.inspect_contrast(self.p)
        with self.assertRaises(ValueError):
            b.open_contrast(self.p, {**self.m, "order": {"a": ["a"]}})
        with self.assertRaises(ValueError):
            b.extend_contrast(self.p, self.h, [], 67)
        with self.assertRaises(ValueError):
            b.extend_contrast(self.p, self.h, [], 65)
        with self.assertRaises(ValueError):
            b.extend_contrast(self.p, self.a["checkpoint"], self.e[:-1], 65)
        with self.assertRaises(ValueError):
            b.extend_contrast(self.p, self.l["checkpoint"], self.e, 33)
        with self.assertRaises(ValueError):
            b.extend_contrast(self.p, self.h, self.e, 65)
        with self.assertRaises(ValueError):
            b.inspect_contrast(self.p, cut=65, check=self.l["checkpoint"])
        with self.assertRaises(ValueError):
            b.inspect_contrast(self.p, cut=64)
        with self.assertRaises(ValueError):
            b.inspect_contrast(self.p, cut=True)
        self.assertEqual(b.inspect_contrast(self.p), old)

    def test_cut_boundaries(self):
        r = b.extend_contrast(self.p, self.h, [], 0)
        s = b.extend_contrast(self.p, r["checkpoint"], [], 1)
        self.assertFalse(s["summary"]["complete"])
        t = b.extend_contrast(self.p, s["checkpoint"], self.e[:2], 5)
        self.assertEqual(t["summary"]["received"], 2)
        with self.assertRaises(ValueError):
            b.extend_contrast(self.p, t["checkpoint"], self.e[:1], 5)
        with self.assertRaises(ValueError):
            b.extend_contrast(self.p, t["checkpoint"], [], 1)
        with self.assertRaises(ValueError):
            b.extend_contrast(self.p, t["checkpoint"], self.e[2:], 64)

    def test_retry_shape_is_strict(self):
        self.add()
        nested = deepcopy(self.e[:-1])
        nested[1]["value"] = float(nested[1]["value"])
        for v in (nested, tuple(self.e[:-1]), None, False, ""):
            with self.assertRaises(ValueError):
                b.extend_contrast(self.p, self.h, v, 65)

    def test_cross_book_or_old_pin(self):
        target = self.root / "another"
        foreign = b.open_contrast(target, self.m)["checkpoint"]
        self.assertNotEqual(foreign, self.h)
        with self.assertRaises(ValueError):
            b.inspect_contrast(self.p, check=foreign)
        with self.assertRaises(ValueError):
            b.inspect_contrast(self.p, focus="A1")
        with self.assertRaises(ValueError):
            b.extend_contrast(self.p, foreign, [], 62)
        copy = self.root / "old"
        shutil.copytree(self.p, copy)
        self.add()
        with self.assertRaises(ValueError):
            b.inspect_contrast(copy, check=self.a["checkpoint"])

    def test_isolated_folder(self):
        with self.assertRaises(ValueError):
            open_trace(self.p, {"A": [1, 3]})
        (self.p / "random").write_text("untouched")
        with self.assertRaises(ValueError):
            b.inspect_contrast(self.p)
        self.assertEqual((self.p / "random").read_text(), "untouched")
        link = self.root / "alias"
        link.symlink_to(self.p, target_is_directory=True)
        with self.assertRaises(ValueError):
            b.inspect_contrast(link)
        other = self.root / "other"
        other.mkdir()
        (other / "contrast.sqlite").symlink_to(self.p / "contrast.sqlite")
        with self.assertRaises(ValueError):
            b.inspect_contrast(other)

    def test_interrupted_return(self):
        real = journal.append

        def lost(*args):
            real(*args)
            raise OSError("interrupted after append")

        with patch.object(journal, "append", side_effect=lost), self.assertRaises(OSError):
            b.extend_contrast(self.p, self.h, self.e, 66)
        receipt = b.extend_contrast(self.p, self.h, self.e, 66)
        self.assertTrue(receipt["replayed"])
        self.assertEqual(b.inspect_contrast(self.p)["seq"], 2)

    def test_stale_simultaneous_applets(self):
        real = journal.append

        def other(file, n, key, event):
            with patch.object(journal, "append", side_effect=real):
                b.extend_contrast(self.p, self.h, [], 3)
            return real(file, n, key, event)

        with (
            patch.object(journal, "append", side_effect=other),
            self.assertRaises(journal.Conflict),
        ):
            b.extend_contrast(self.p, self.h, self.e, 66)
        self.assertEqual(b.inspect_contrast(self.p)["cuts"][0]["before"], 3)

    def test_no_earlier_read_if_later_damage(self):
        self.add()
        with closing(sqlite3.connect(self.p / "contrast.sqlite")) as db, db:
            db.execute("DELETE FROM corework_journal_v1 WHERE seq=3")
        with self.assertRaises(sqlite3.DatabaseError):
            b.inspect_contrast(self.p, cut=65)

    def test_pin_and_view_bind_recovered_history(self):
        self.add()
        rows = list(journal.read(self.p / "contrast.sqlite"))
        other = self.root / "fresh"
        other.mkdir()
        for n, row in enumerate(rows):
            e = row["event"]
            if n == 2:
                e["summary"]["complete"] = False
            journal.append(other / "contrast.sqlite", n, row["key"], e)
        with self.assertRaises(ValueError):
            b.inspect_contrast(other, cut=65)

    def test_bounds_on_uninitialized_and_max_cuts(self):
        plain = self.root / "empty"
        plain.mkdir()
        with self.assertRaises(ValueError):
            b.inspect_contrast(plain)
        with self.assertRaises(ValueError):
            b.extend_contrast(plain, self.h, [], 1)
        with patch.object(b, "MAX_CUTS", 2):
            self.add()
            still = b.extend_contrast(self.p, self.a["checkpoint"], self.e[-1:], 66)
            self.assertTrue(still["replayed"])
            with self.assertRaises(ValueError):
                b.extend_contrast(self.p, self.l["checkpoint"], [], 67)
