"""Run with python -B -m unittest -v test_journal. All files are disposable."""

import multiprocessing
import os
import sqlite3
import unittest
from contextlib import closing, contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from corework import journal


def _worker(pipe, path, request):
    with pipe:
        pipe.send("ready")
        pipe.recv()
        try:
            answer = journal.append(path, *request)
        except journal.Conflict:
            answer = "conflict"
        pipe.send(answer)


def _interrupted(pipe, path, before):
    # Wrap only this child process's real connection. The trace runs before
    # COMMIT, after INSERT. Simulate a second crash after COMMIT, before reply.
    connect = sqlite3.connect

    def observe(*args, **kwargs):
        db = connect(*args, **kwargs)

        def pause(sql):
            if sql.strip().upper() == "COMMIT":
                pipe.send((db.in_transaction, db.total_changes))
                pipe.recv()
                os._exit(71)

        if before:
            db.set_trace_callback(pause)
        return db

    with patch.object(sqlite3, "connect", observe):
        journal.append(path, 1, "lost", {"n": 2})
    os._exit(72)


@contextmanager
def _children(target, requests):
    ctx = multiprocessing.get_context("spawn")
    children = []
    try:
        for args in requests:
            parent, child = ctx.Pipe()
            proc = ctx.Process(target=target, args=(child, *args))
            proc.start()
            child.close()
            children.append((proc, parent))
        yield children
    finally:
        for proc, pipe in children:
            if proc.is_alive():
                proc.kill()
            proc.join(10)
            pipe.close()
            proc.close()


class Files(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.path = self.root / "计数 ?#%+&.sqlite"

    def sql(self, command):
        with closing(sqlite3.connect(self.path)) as db, db:
            return db.execute(command).fetchall()


class JournalTests(Files):
    def test_read_does_not_initialize(self):
        self.assertEqual(journal.read(self.path), [])
        self.assertEqual(list(self.root.iterdir()), [])
        self.sql("CREATE TABLE events (batch TEXT, at REAL, action TEXT, detail TEXT)")
        self.sql("INSERT INTO events VALUES ('b', 1, 'planned', '{}')")
        original = self.path.read_bytes(), self.path.stat().st_mtime_ns
        self.assertEqual(journal.read(str(self.path)), [])
        self.assertEqual((self.path.read_bytes(), self.path.stat().st_mtime_ns), original)
        self.assertEqual(list(self.root.iterdir()), [self.path])
        self.assertEqual(journal.append(self.path, 0, "a", {"n": 1}), 1)
        self.assertEqual(self.sql("SELECT * FROM events"), [("b", 1.0, "planned", "{}")])
        self.sql("INSERT INTO events VALUES ('b', 2, 'running', '{}')")
        self.assertEqual(journal.read(self.path), [{"seq": 1, "key": "a", "event": {"n": 1}}])

    def test_fresh_objects_and_independent_files(self):
        data = {"中文": [1, 2.0, {}, [], None, True, "a\0b", "🍐"]}
        key = "7.-_" + "A" * 60
        self.assertEqual(journal.append(str(self.path), 0, key, data), 1)
        data["中文"].clear()
        rows = journal.read(self.path)
        self.assertEqual(rows[0]["event"]["中文"], [1, 2.0, {}, [], None, True, "a\0b", "🍐"])
        rows[0]["event"].clear()
        self.assertTrue(journal.read(self.path)[0]["event"])
        self.assertEqual(journal.append(self.root / "second", 0, key, {"x": 7}), 1)
        self.assertEqual(journal.append(self.path, 1, key.lower(), {"x": 7}), 2)

    def test_replay_and_conflict(self):
        event = {"a": 1, "b": {"x": 2, "c": [2, 3]}}
        with self.assertRaises(journal.Conflict):
            journal.append(self.path, 1, "first", event)
        self.assertFalse(self.path.exists())
        self.assertEqual(journal.append(self.path, 0, "first", event), 1)
        for i in range(1, 5):
            self.assertEqual(journal.append(self.path, i, str(i), event), i + 1)
        original = journal.read(self.path)
        for old in [0, 2, 5]:
            self.assertEqual(journal.append(self.path, old, "first",
                                            {"b": {"c": [2, 3], "x": 2}, "a": 1}), 1)
        for other in [dict(event, a=True), dict(event, a=1.0), {"a": 1},
                      dict(event, b={"x": 2, "c": [3, 2]})]:
            with self.assertRaises(journal.Conflict):
                journal.append(self.path, 5, "first", other)
        for count, key in [(4, "new"), (6, "first"), (10**30, "new")]:
            with self.assertRaises(journal.Conflict):
                journal.append(self.path, count, key, event)
        self.assertEqual(journal.read(self.path), original)
        self.assertTrue(issubclass(journal.Conflict, ValueError))

    def test_invalid_never_creates_a_file(self):
        cycle = {}
        cycle["self"] = cycle
        invalid = [None, {}, [], (), 42, "a", {0: 1}, {"nested": [{2: "x"}]}, cycle,
                   {"a": ()}, {"a": b"bad"}, {"a": object()}, {"\udc00": 1},
                   {"a": "\ud800"}, {"a": float("inf")}, {"a": float("nan")}]
        cases = [(0, "a", event) for event in invalid]
        cases += [(n, "a", {"n": 1}) for n in [True, False, "0", -1, None, 0.0]]
        cases += [(0, key, {"n": 1}) for key in
                  ["", "汉", "a\n", "a/", "-x", ".x", "_x", "x"*65, 1, None, b"a"]]
        for case in cases:
            with self.assertRaises(ValueError) as error:
                journal.append(self.path, *case)
            self.assertNotIsInstance(error.exception, journal.Conflict)
        for path in [None, b"x", "", self.root, ":memory:", "bad\0name"]:
            with self.assertRaises(ValueError):
                journal.read(path)
            with self.assertRaises(ValueError):
                journal.append(path, 0, "a", {"x": 0})
        self.assertEqual(list(self.root.iterdir()), [])

    def check_damage(self):
        with self.assertRaises(journal.CorruptJournal):
            journal.read(self.path)
        with self.assertRaises(journal.CorruptJournal):
            journal.append(self.path, 0, "a", {"n": 1})

    def test_damage_and_table_collision(self):
        self.path.write_bytes(b"invalid database" * 32)
        self.check_damage()
        self.path.unlink()
        self.sql("CREATE TABLE corework_journal_v1 (unrelated TEXT)")
        self.check_damage()
        self.assertEqual(self.sql("SELECT * FROM corework_journal_v1"), [])

    def test_gaps_tail_loss_and_wrong_storage(self):
        table = "corework_journal_v1"
        for edit in [f"DELETE FROM {table} WHERE seq=1", f"DELETE FROM {table} WHERE seq=2",
                     f"UPDATE {table} SET event='{{}}'", f"UPDATE {table} SET event='{{'",
                     f"UPDATE {table} SET key='renamed' WHERE seq=2",
                     f"UPDATE {table} SET event=CAST(x'80' AS TEXT)",
                     f"UPDATE {table} SET digest='0'", f"UPDATE {table} SET seq=4 WHERE seq=2"]:
            with self.subTest(edit=edit):
                journal.append(self.path, 0, "a", {"n": 1})
                journal.append(self.path, 1, "b", {"n": 2})
                self.sql(edit)
                self.check_damage()
                self.path.unlink()

    def test_locked_is_not_empty_or_conflict(self):
        journal.append(self.path, 0, "a", {"n": 1})
        connect = sqlite3.connect

        def impatient(*args, **kwargs):
            kwargs["timeout"] = 0
            return connect(*args, **kwargs)

        with closing(connect(self.path)) as locker, patch.object(sqlite3, "connect", impatient):
            locker.execute("BEGIN EXCLUSIVE")
            for call in [lambda: journal.read(self.path),
                         lambda: journal.append(self.path, 1, "b", {"n": 2})]:
                with self.assertRaises(sqlite3.OperationalError) as error:
                    call()
                self.assertEqual(error.exception.sqlite_errorcode, sqlite3.SQLITE_BUSY)
        self.assertEqual(len(journal.read(self.path)), 1)

    def test_read_sees_live_wal(self):
        with closing(sqlite3.connect(self.path)) as other:
            self.assertEqual(other.execute("PRAGMA journal_mode=WAL").fetchone(), ("wal",))
            other.execute("BEGIN")
            other.execute("SELECT * FROM sqlite_master").fetchall()
            self.assertEqual(journal.append(self.path, 0, "a", {"n": 1}), 1)
            self.assertTrue(Path(str(self.path) + "-wal").exists())
            self.assertEqual(journal.read(self.path)[0]["event"], {"n": 1})


class ProcessTests(Files):
    def race(self, requests):
        with _children(_worker, [(self.path, req) for req in requests]) as group:
            for _, pipe in group:
                self.assertTrue(pipe.poll(20))
                self.assertEqual(pipe.recv(), "ready")
            for _, pipe in group:
                pipe.send("go")
            answers = []
            for proc, pipe in group:
                self.assertTrue(pipe.poll(20))
                answers.append(pipe.recv())
                proc.join(20)
                self.assertEqual(proc.exitcode, 0)
            return answers

    def test_cold_race_and_next_round(self):
        requests = [(0, str(i), {"n": i}) for i in range(4)]
        answers = self.race(requests)
        self.assertCountEqual(answers, [1] + ["conflict"] * 3)
        winner = answers.index(1)
        self.assertEqual(journal.read(self.path)[0]["key"], str(winner))
        for i, (_, key, event) in enumerate(requests):
            if i != winner:
                n = len(journal.read(self.path))
                self.assertEqual(journal.append(self.path, n, key, event), n + 1)
        self.assertEqual(self.race(requests), [1 if i == winner else 2 + i - (i > winner)
                                               for i in range(4)])
        self.assertEqual(len(journal.read(self.path)), 4)

    def test_same_key_equal_then_different(self):
        self.assertEqual(self.race([(0, "a", {"n": 0})] * 4), [1] * 4)
        answers = self.race([(1, "b", {"n": i % 2}) for i in range(4)])
        self.assertCountEqual(answers, [2, 2, "conflict", "conflict"])
        self.assertEqual(journal.read(self.path)[1]["event"]["n"], answers.index(2) % 2)
        self.assertEqual(answers[0], answers[2])

    def test_death_before_commit(self):
        journal.append(self.path, 0, "a", {"n": 1})
        with _children(_interrupted, [(self.path, True)]) as group:
            proc, pipe = group[0]
            self.assertTrue(pipe.poll(20))
            self.assertEqual(pipe.recv(), (True, 1))
            self.assertEqual([row["key"] for row in journal.read(self.path)], ["a"])
            pipe.send("stop")
            proc.join(20)
            self.assertEqual(proc.exitcode, 71)
        self.assertEqual(len(journal.read(self.path)), 1)
        self.assertEqual(journal.append(self.path, 1, "lost", {"n": 2}), 2)

    def test_death_after_commit_before_ack(self):
        journal.append(self.path, 0, "a", {"n": 1})
        with _children(_interrupted, [(self.path, False)]) as group:
            proc, _ = group[0]
            proc.join(20)
            self.assertEqual(proc.exitcode, 72)
        self.assertEqual(journal.append(self.path, 2, "later", {"n": 3}), 3)
        self.assertEqual(self.race([(1, "lost", {"n": 2})]), [2])
        self.assertEqual([row["seq"] for row in journal.read(self.path)], [1, 2, 3])


if __name__ == "__main__":
    unittest.main()
