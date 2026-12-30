"""Temporal isolation, closed inputs and the distinction between a hold and a warning."""

import os
import shutil
import tempfile
import unittest
from pathlib import Path

from corework import journal
from corework.contract import fingerprint
from corework.learner import fit
from corework.selection import select
from corework.warning import example, summary
from corework.watchbook import inspect_book, open_book, record


def prepare(t, a=7, b=5, c=6):
    return {
        "op": "prepare",
        "tick": t,
        "records": [
            {"tick": t - 1, "seen": t - 1, "source": k, "value": v}
            for k, v in zip("abc", [a, b, c])
            if v is not None
        ],
    }


def ask(name="i", q="west"):
    return {"op": "advise", "id": name, "query": q}


def answer(name="i", value="late", t=1):
    return {"op": "feedback", "id": name, "outcome": value, "tick": t}


class Book(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.book = self.root / "experiment"
        self.table, self.ref = example()
        self.opened = open_book(self.book, self.table, self.ref)
        self.at = self.opened["checkpoint"]

    def send(self, command):
        r = record(self.book, self.at, command)
        self.assertFalse(r["execution_authorized"])
        self.assertTrue(r["advisory"])
        self.assertFalse(r["replayed"])
        self.at = r["checkpoint"]
        return r

    def deny(self, command):
        before = inspect_book(self.book)
        with self.assertRaises(ValueError):
            record(self.book, self.at, command)
        self.assertEqual(before, inspect_book(self.book))

    def test_delay_is_not_an_early_warning(self):
        first = self.send(prepare(1))
        decision = self.send(ask())
        self.assertIsNone(decision["output"])
        self.assertEqual(decision["event"]["proposal"], "ok")
        self.assertEqual(decision["prepared_at"], first["checkpoint"])
        self.send(prepare(2))
        self.assertEqual(self.send(ask("j", "east"))["output"], "ok")
        self.send(answer("j", "late", 3))
        before = inspect_book(self.book)
        self.assertEqual(before["score"]["first"], [1, 2])
        self.assertEqual(before["first_error"]["verdict"], "unresolved")
        self.assertIn("未收反馈  i", summary(before))
        self.send(answer("i", "late", 4))
        after = inspect_book(self.book, check=first["checkpoint"])
        self.assertEqual(after["score"]["first"], [1])
        self.assertEqual(after["first_error"]["verdict"], "flagged")
        self.assertEqual(after["first_error"]["prepared_at"], first["checkpoint"])
        self.assertEqual(before["receipts"], after["receipts"][:-1])
        self.assertEqual(after["stopped"], {"east": "j", "west": "i"})
        self.assertEqual([r["observed"] for r in after["decisions"]], [4, 3])
        self.assertEqual(after["score"]["saved"], 1)
        self.assertIn("首错在第 1 项", summary(after))

    def test_missing_is_withheld_but_not_credited(self):
        self.send(prepare(1, b=None))
        self.assertIsNone(self.send(ask())["output"])
        report = inspect_book(self.book)
        self.assertTrue(report["score"]["may_be_clean"])
        self.assertEqual(report["first_error"]["verdict"], "unresolved")
        self.send(answer())
        report = inspect_book(self.book)
        self.assertEqual(report["first_error"]["verdict"], "unavailable")
        self.assertEqual(report["score"]["saved"], 1)
        self.assertIn("不能算提前识别", summary(report))

    def test_first_miss_is_not_rewritten_by_later_stops(self):
        self.send(prepare(1, b=7))
        self.assertEqual(self.send(ask())["output"], "ok")
        self.send(answer())
        frame = self.send(prepare(2, b=7))["frame"]
        self.assertEqual(
            {r["query"]: r["state"] for r in frame["rows"]}, {"east": "pass", "west": "hold"}
        )
        self.assertIsNone(self.send(ask("j"))["output"])
        report = inspect_book(self.book)
        self.assertEqual(report["first_error"]["verdict"], "missed")
        self.assertEqual(report["score"]["first"], [1])
        self.assertEqual(report["score"]["pending"], 1)
        self.assertEqual(report["decisions"][1]["proposal"], "ok")

    def test_time_order_and_closed_fields(self):
        self.deny(ask())
        self.deny(answer())
        self.deny(dict(prepare(1), query="east"))
        self.deny(dict(prepare(1), records=prepare(2)["records"]))
        self.deny(prepare(True))
        self.send(prepare(2))
        self.deny(prepare(3))
        self.deny(answer(t=3))
        self.deny(ask("i", "new"))
        self.deny(dict(ask(), outcome="late"))
        self.send(ask())
        self.deny(answer(t=1))
        self.deny(ask("j"))
        self.deny(answer("j", t=2))
        self.send(answer(t=2))
        self.deny(answer(t=3))
        self.deny(dict(prepare(3), records=prepare(1)["records"]))
        # An old reading can arrive now. It cannot replace a newer event.
        batch = prepare(3, b=7)
        batch["records"].append({"source": "a", "seen": 2, "tick": 0, "value": 99})
        self.assertEqual(self.send(batch)["frame"]["latest"]["a"]["value"], 7)
        self.assertIn("尚待请求", summary(inspect_book(self.book)))
        self.deny(ask())

    def test_frozen_table_and_exact_retries(self):
        start = self.at
        a = self.send(prepare(1))
        b = self.send(ask())
        self.send(answer())
        self.assertEqual(record(self.book, start, prepare(1)), {**a, "replayed": True})
        self.assertEqual(record(self.book, a["checkpoint"], ask()), {**b, "replayed": True})
        self.assertEqual(
            open_book(self.book, self.table, self.ref), {**self.opened, "replayed": True}
        )
        self.assertEqual(inspect_book(self.book)["seq"], 4)
        for cmd in (prepare(1, b=2), prepare(2), ask("i", "east")):
            with self.assertRaises(ValueError):
                record(self.book, start, cmd)
        self.deny(ask("i"))
        self.assertEqual(self.opened["version"], fingerprint(self.table))
        for table, ref in ((dict(self.table, min_runs=5), self.ref), (self.table, {})):
            with self.assertRaises(ValueError):
                open_book(self.book, table, ref)
        with self.assertRaises(ValueError):
            open_book(self.book, self.table, self.ref, start=True)

    def test_no_cross_book_reuse_or_silent_rollback(self):
        clone = self.root / "earlier"
        shutil.copytree(self.book, clone)
        other = self.root / "other"
        head = open_book(other, self.table, self.ref)["checkpoint"]
        self.assertNotEqual(head, self.at)
        with self.assertRaises(ValueError):
            record(other, self.at, prepare(1))
        self.send(prepare(1))
        with self.assertRaises(ValueError):
            inspect_book(clone, check=self.at)
        self.assertEqual(inspect_book(clone)["seq"], 1)

    def test_even_valid_journal_rows_must_reproduce(self):
        self.send(prepare(1))
        self.send(ask())
        path = self.root / "changed"
        path.mkdir()
        for row in journal.read(self.book / "advice.sqlite"):
            event = row["event"]
            if row["seq"] == 3:
                event["result"]["output"] = "fabricated"
            journal.append(path / "advice.sqlite", row["seq"] - 1, row["key"], event)
        with self.assertRaisesRegex(ValueError, "recomputed"):
            inspect_book(path)

    def test_table_can_abstain_or_lack_coverage(self):
        runs = [{"run": str(i), "steps": [["unknown", "ok"], ["west", "ok"]]} for i in range(4)]
        for n, table in enumerate((fit(runs), select(runs, 2, ["pad", "empty"]))):
            self.book = self.root / str(n)
            self.at = open_book(self.book, table, self.ref, start=True)["checkpoint"]
            self.send(prepare(1, b=7))
            x = self.send(ask("i", "unknown"))
            self.assertIsNone(x["output"])
            self.assertEqual(x["status"]["state"], "unknown")
            self.send(prepare(2, b=7))
            y = self.send(ask("j", "east"))
            self.assertIsNone(y["output"])
            self.assertIsNone(y["event"]["proposal"])
            self.assertEqual(inspect_book(self.book)["score"]["unanswered"], 1)

    def test_book_does_not_alias_workspace_and_other_files(self):
        db = self.book / "advice.sqlite"
        before = db.read_bytes()
        (self.root / "corework.sqlite").write_bytes(b"untouched")
        with self.assertRaises(ValueError):
            open_book(self.root, self.table, self.ref)
        self.assertEqual((self.root / "corework.sqlite").read_bytes(), b"untouched")
        folder = self.root / "link"
        folder.symlink_to(self.book, target_is_directory=True)
        with self.assertRaises(ValueError):
            inspect_book(folder)
        for suffix in ("", "-journal", "-wal", "-shm"):
            d = self.root / ("try" + suffix)
            d.mkdir()
            (d / ("advice.sqlite" + suffix)).symlink_to(db)
            with self.assertRaises(ValueError):
                open_book(d, self.table, self.ref)
        os.link(db, self.root / "duplicate")
        with self.assertRaises(ValueError):
            inspect_book(self.book)
        self.assertEqual(before, db.read_bytes())

    def test_durable_replay_uses_only_prepared_values(self):
        from tests.test_returning import read, ref

        old, _ = example()
        with tempfile.TemporaryDirectory() as folder:
            h = open_book(folder, old, ref(), confirm_return=True)["checkpoint"]
            for t, x in enumerate([1, 8, 14], 1):
                h = record(folder, h, {"op": "prepare", "tick": t, "records": read(t, x)})[
                    "checkpoint"
                ]
                h = record(folder, h, {"op": "advise", "id": str(t), "query": "west"})[
                    "checkpoint"
                ]
            self.assertEqual(
                [r["hold"] for r in inspect_book(folder, check=h)["decisions"]],
                [True, True, False],
            )
            with self.assertRaises(ValueError):
                open_book(folder, old, ref())

    def test_long_prefix_projection_matches_the_full_arrival_history(self):
        from corework.guard import Guard

        all_rows = []
        reader = Guard(self.ref)
        for t in range(1, 16):
            command = prepare(t, a=t % 9, b=t % 8, c=None if t % 3 == 0 else 6)
            if t > 2:
                command["records"].extend(
                    [
                        {"source": "b", "tick": t - 3, "seen": t - 1, "value": -20},
                        {
                            "source": "c",
                            "tick": t - 2,
                            "seen": t - 1,
                            "value": 6 if (t - 1) % 3 != 0 else 4,
                        },
                    ]
                )
            all_rows.extend(command["records"])
            stored = self.send(command)["frame"]
            self.assertEqual(stored, reader.scan(all_rows, t))
            self.send(ask(str(t)))
        self.assertEqual(inspect_book(self.book)["score"]["pending"], 15)
