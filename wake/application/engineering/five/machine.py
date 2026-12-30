"""Two private local histories and two independent sets of rows in one WAL database."""

import hashlib
import json
import multiprocessing
import sqlite3
from contextlib import ExitStack, closing, contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

CHECK = TestCase()
TABLES = ("images", "labels")
SNAPSHOT = sqlite3.SQLITE_BUSY_SNAPSHOT


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"))


def seal(value):
    return hashlib.sha256(canonical(value).encode()).hexdigest()


def connect(path):
    db = sqlite3.connect(path, isolation_level=None, timeout=15)
    db.execute("PRAGMA synchronous=NORMAL")
    return db


class Worker:
    """Only the policy function sees the local decision input. Storage order is external."""

    def __init__(self, db, table):
        self.db = db
        self.table = table
        self.past = []
        self.receipt = None

    def reset(self, rule, mode, schedule, change):
        CHECK.assertFalse(self.db.in_transaction)
        self.rule, self.mode, self.schedule, self.change = rule, mode, schedule, change
        self.past = []
        self.receipt = None
        self.evidence = []
        return "ready"

    def arrive(self, now):
        CHECK.assertIsNone(self.receipt)
        k = len(self.past)
        if self.past:
            CHECK.assertLessEqual(self.past[-1][-1], now)
        if self.change and k == self.change[0]:
            _, past_index, replacement = self.change
            a, w, d = self.past[past_index]
            CHECK.assertEqual(w, 0)
            CHECK.assertGreater(d, replacement)
            self.past[past_index] = (a, w, replacement)
        prior = tuple(self.past) if self.mode != "erase" else ()
        source = None
        if self.mode == "immediate":
            wait = 0
        elif self.mode == "fixed":
            wait = int(k > 0)
        elif self.mode == "rotate":
            wait = self.schedule[k]
        elif self.mode in ("local", "erase", "mismatch"):
            wait, source = self.rule(prior, now, self.mode == "mismatch")
        else:
            raise ValueError("unknown decision rule")
        CHECK.assertIn(wait, (0, 1))
        if k == 0:
            CHECK.assertEqual(wait, 0)
        self.evidence.append([now, prior, wait, source])
        self.receipt = (k, now, now+wait)
        return wait, source

    def begin(self):
        self.db.execute("BEGIN")
        progress = self.db.execute(f"SELECT max(k) FROM {self.table}").fetchone()[0]
        k = self.receipt[0]
        CHECK.assertEqual(progress, k-1 if k else None)
        return "opened"

    def commit(self, tick):
        k, arrived, offer = self.receipt
        CHECK.assertLessEqual(offer, tick)
        try:
            self.db.execute(f"INSERT INTO {self.table} VALUES(?,?,?,?,?)",
                            (k, arrived, offer, tick, tick+1))
            self.db.execute("COMMIT")
        except sqlite3.OperationalError as exc:
            if exc.sqlite_errorcode not in (SNAPSHOT, sqlite3.SQLITE_BUSY):
                raise
            CHECK.assertTrue(self.db.in_transaction)
            return exc.sqlite_errorcode
        self.past.append((arrived, offer-arrived, tick+1))
        self.receipt = None
        return 0

    def work(self, tick):
        self.begin()
        return self.commit(tick)

    def restore(self, tick):
        CHECK.assertTrue(self.db.in_transaction)
        self.db.execute("ROLLBACK")
        # Validate the last good own row before the next attempt.
        prev = self.db.execute(f"SELECT max(k) FROM {self.table}").fetchone()[0]
        k = self.receipt[0]
        CHECK.assertEqual(prev, k-1 if k else None)
        return tick

    def finish(self):
        CHECK.assertIsNone(self.receipt)
        CHECK.assertFalse(self.db.in_transaction)
        return seal(self.evidence)


def _serve(link, path, table):
    with link, closing(connect(path)) as db:
        w = Worker(db, table)
        commands = {name: getattr(w, name) for name in
                    ("reset", "arrive", "begin", "commit", "work", "restore", "finish")}
        while (packet := link.recv()) is not None:
            link.send(commands[packet[0]](*packet[1:]))


class Channel:
    def __init__(self, link):
        self.link = link

    def send(self, *packet):
        self.link.send(packet)

    def take(self):
        if not self.link.poll(60):
            raise TimeoutError("worker stalled")
        return self.link.recv()

    def ask(self, *packet):
        self.send(*packet)
        return self.take()


@contextmanager
def _child(path, table):
    ctx = multiprocessing.get_context("spawn")
    parent, peer = ctx.Pipe()
    actor = ctx.Process(target=_serve, args=(peer, path, table))
    actor.start()
    peer.close()
    try:
        yield Channel(parent)
        parent.send(None)
        actor.join(60)
        CHECK.assertEqual(actor.exitcode, 0)
    finally:
        if actor.is_alive():
            actor.kill()
        actor.join(10)
        parent.close()
        actor.close()


@contextmanager
def workplace():
    with TemporaryDirectory() as root, ExitStack() as stack:
        path = Path(root) / "jobs.sqlite"
        db = stack.enter_context(closing(connect(path)))
        CHECK.assertEqual(db.execute("PRAGMA journal_mode=WAL").fetchone(), ("wal",))
        for table in TABLES:
            db.execute(f"CREATE TABLE {table}(k INTEGER PRIMARY KEY, arrived INTEGER, "
                       "offered INTEGER, started INTEGER, finished INTEGER)")
        agents = [stack.enter_context(_child(path, table)) for table in TABLES]
        yield db, agents
        CHECK.assertEqual(db.execute("PRAGMA integrity_check").fetchall(), [("ok",)])


def clear(db):
    for table in TABLES:
        db.execute(f"DELETE FROM {table}")


def collect(db):
    return [list(db.execute(f"SELECT * FROM {t} ORDER BY k")) for t in TABLES]


def solo(db, agents, side, tick):
    """New isolated run supplying a real uncontested completion for one past decision."""
    clear(db)
    actor = agents[side]
    CHECK.assertEqual(actor.ask("reset", None, "immediate", None, None), "ready")
    CHECK.assertEqual(actor.ask("arrive", tick), (0, None))
    CHECK.assertEqual(actor.ask("work", tick), 0)
    rows = collect(db)
    CHECK.assertFalse(rows[1-side])
    CHECK.assertEqual(rows[side], [(0, tick, tick, tick, tick+1)])
    return rows[side][0][-1]


def play(db, agents, case, rule, mode, schedules=(None, None), replace=None):
    """Fix both private decisions before opening the corresponding write opportunity."""
    clear(db)
    for s, client in enumerate(agents):
        change = replace[1:] if replace and replace[0] == s else None
        CHECK.assertEqual(client.ask("reset", rule, mode, schedules[s], change), "ready")
    env, left, right, order = case
    CHECK.assertIn(env, ("later", "inline", "queue"))
    CHECK.assertEqual(len(left), len(right))
    CHECK.assertEqual(len(left), len(order))
    trigger, conflicts = None, ""
    for k, (a, b, owner) in enumerate(zip(left, right, order)):
        arrivals = [8*k+int(a), 8*k+int(b)]
        for i, client in enumerate(agents):
            client.send("arrive", arrivals[i])
        decisions = [client.take() for client in agents]
        for i in sorted(range(2), key=lambda s: (arrivals[s], s)):
            wait, evidence = decisions[i]
            if wait and trigger is None:
                trigger = [i, k, evidence]
        offers = [arrivals[i]+decisions[i][0] for i in range(2)]
        if offers[0] != offers[1]:
            for i in sorted(range(2), key=offers.__getitem__):
                CHECK.assertEqual(agents[i].ask("work", offers[i]), 0)
            conflicts += "."
        else:
            first, t = int(owner), offers[0]
            other = 1-first
            conflicts += str(other)
            if env == "queue":
                CHECK.assertEqual(agents[first].ask("work", t), 0)
                CHECK.assertEqual(agents[other].ask("work", t+1), 0)
            else:
                for c in agents:
                    c.send("begin")
                for c in agents:
                    CHECK.assertEqual(c.take(), "opened")
                CHECK.assertEqual(agents[first].ask("commit", t), 0)
                CHECK.assertEqual(agents[other].ask("commit", t), SNAPSHOT)
                recover = t + int(env == "later")
                CHECK.assertEqual(agents[other].ask("restore", recover), recover)
                CHECK.assertEqual(agents[other].ask("work", recover+1), 0)
    stamps = [s.ask("finish") for s in agents]
    # Rebuild every duration from committed rows. Never use missing receipts as short jobs.
    records = collect(db)
    words, busy = [], set()
    for i, rows in enumerate(records):
        CHECK.assertEqual(len(rows), len(order))
        word = ""
        for j, (index, arrived, offered, began, done) in enumerate(rows):
            CHECK.assertEqual((index, arrived), (j, 8*j+int(case[1+i][j])))
            CHECK.assertEqual(done, began+1)
            CHECK.assertNotIn(began, busy)
            busy.add(began)
            CHECK.assertIn(offered-arrived, (0, 1))
            CHECK.assertIn(began-offered, (0, 1, 2))
            CHECK.assertLess(done, 8*j+8)
            word += str((offered-arrived)*3 + (began-offered))
        words.append(word)
    return [*words, conflicts, seal(stamps)], trigger
