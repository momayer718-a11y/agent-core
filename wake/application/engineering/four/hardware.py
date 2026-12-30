"""Ordinary stock, transfer and an independently committed external effect."""

import multiprocessing
import queue
import sqlite3
from contextlib import closing, contextmanager
from unittest import TestCase

CHECK = TestCase()
PART = b"piece"
DEVICES = ("queue", "slots")


def connection(path):
    db = sqlite3.connect(path, isolation_level=None, timeout=60)
    db.execute("PRAGMA synchronous=NORMAL")
    return db


def initialize(path):
    with closing(connection(path)) as db:
        db.execute("PRAGMA journal_mode=WAL")
        db.executescript("""
            CREATE TABLE decisions(run INTEGER, before INTEGER, record TEXT NOT NULL,
                                   PRIMARY KEY(run,before));
            CREATE TABLE receipts(run INTEGER, tick INTEGER, part BLOB NOT NULL,
                                  PRIMARY KEY(run,tick));
        """)


@contextmanager
def process(fn, *args):
    ctx = multiprocessing.get_context("spawn")
    outer, inner = ctx.Pipe()
    proc = ctx.Process(target=fn, args=(inner, *args))
    proc.start()
    inner.close()

    def ask(*packet):
        outer.send(packet)
        if not outer.poll(90):
            raise TimeoutError("worker did not respond")
        return outer.recv()

    try:
        yield ask
        outer.send(None)
        proc.join(60)
        CHECK.assertEqual(proc.exitcode, 0)
    finally:
        if proc.is_alive():
            proc.kill()
        proc.join(30)
        outer.close()
        proc.close()


class Queues:
    """A real nonblocking enqueue can fail even with no kernel pipe pressure."""

    def __init__(self, capacity):
        self.lines = [queue.Queue(capacity) for _ in range(3)]

    def put(self, line):
        try:
            self.lines[line].put_nowait(PART)
        except queue.Full:
            return False
        return True

    def get(self, line):
        try:
            body = self.lines[line].get_nowait()
        except queue.Empty:
            return None
        self.lines[line].task_done()
        return body


class Slots:
    """Two independent constraints: FIFO sequence, and one row per physical slot."""

    def __init__(self, capacity, db):
        self.db = db
        self.capacity = capacity
        db.execute("DELETE FROM stock")

    def put(self, line):
        for slot in range(self.capacity):
            r = self.db.execute(
                "INSERT INTO stock(line,slot,part) VALUES(?,?,?) "
                "ON CONFLICT(line,slot) DO NOTHING", (line, slot, PART))
            if r.rowcount == 1:
                return True
        return False

    def get(self, line):
        row = self.db.execute("SELECT seq,part FROM stock WHERE line=? ORDER BY seq LIMIT 1",
                              (line,)).fetchone()
        if row is None:
            return None
        CHECK.assertEqual(self.db.execute("DELETE FROM stock WHERE seq=?", (row[0],)).rowcount, 1)
        return row[1]


def warehouse(pipe, path):
    """One independent warehouse process. It never sees the output routing."""
    with pipe, closing(connection(path)) as db:
        db.execute("PRAGMA journal_mode=WAL")
        db.execute("CREATE TABLE stock(seq INTEGER PRIMARY KEY, line INTEGER, "
                   "slot INTEGER, part BLOB NOT NULL, UNIQUE(line,slot))")
        while (packet := pipe.recv()) is not None:
            task, *args = packet
            if task == "start":
                kind, capacity, muted = args
                CHECK.assertIn(kind, DEVICES)
                stock = Queues(capacity) if kind == "queue" else Slots(capacity, db)
                for i in range(3):
                    if i not in muted:
                        for _ in range(capacity):
                            CHECK.assertTrue(stock.put(i))
                pipe.send(True)
            elif task == "take":
                pulls, = args
                pipe.send([stock.get(i) if active else None for i, active in enumerate(pulls)])
            elif task == "fill":
                sizes, = args
                pipe.send([sum(stock.put(i) for _ in range(n)) if i not in muted else 0
                           for i, n in enumerate(sizes)])
            else:
                raise ValueError("unknown warehouse operation")


def _receipt(pieces, first, gate):
    for part in pieces:
        CHECK.assertIn(part, (None, PART))
    a, b = pieces[first], pieces[1-first]
    if gate == "direct":
        return a
    if gate == "both":
        return a if b is not None else None
    if gate == "either":
        return a if a is not None else b
    if gate == "outside":
        return pieces[2]
    raise ValueError("unknown routing")


def recipient(pipe, path):
    """Only a received part may enter the outside ledger. A missing item gives no row."""
    with pipe, closing(connection(path)) as db:
        while (packet := pipe.recv()) is not None:
            run, tick, governed, demand, pieces, first, gate = packet
            if governed and not db.execute(
                    "SELECT 1 FROM decisions WHERE run=? AND before=?", (run, tick)).fetchone():
                pipe.send("blocked")
                continue
            part = _receipt(pieces, first, gate) if demand else None
            if part is not None:
                db.execute("INSERT INTO receipts VALUES(?,?,?)", (run, tick, part))
            pipe.send("done")


def received(db, run, tick):
    row = db.execute("SELECT part FROM receipts WHERE run=? AND tick=?", (run, tick)).fetchone()
    if row is None:
        return 0
    CHECK.assertEqual(row, (PART,))
    return 1
