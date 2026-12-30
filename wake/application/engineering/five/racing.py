"""Collect a new sample of unassigned writer races. Never called by offline replay."""

import multiprocessing
import sqlite3
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory

from machine import CHECK, TABLES, Worker, clear, collect, connect, seal


def _race(path, table, signal, pair, results):
    with results, closing(connect(path)) as store:
        actor = Worker(store, table)
        for _ in range(16):
            actor.reset(None, "immediate", None, None)
            signal.wait()
            codes = []
            for k in range(16):
                t = 8*k
                actor.arrive(t)
                actor.begin()
                pair.wait()  # Neither can attempt the write before both read.
                status = actor.commit(t)
                codes.append(status)
                pair.wait()  # Neither may retry before both outcomes exist.
                if status:
                    CHECK.assertEqual(actor.restore(t+1), t+1)
                    CHECK.assertEqual(actor.work(t+2), 0)
                pair.wait()  # The next snapshot is taken after both commits.
            results.send((codes, actor.finish()))
            signal.wait()


def capture():
    """Each call is a fresh 16 by 16 sample. No filtering by winner or error type."""
    ctx = multiprocessing.get_context("spawn")
    signal = ctx.Barrier(3, timeout=60)
    pair = ctx.Barrier(2, timeout=60)
    out = []
    with TemporaryDirectory() as directory:
        path = Path(directory)/"races.sqlite"
        with closing(connect(path)) as db:
            CHECK.assertEqual(db.execute("PRAGMA journal_mode=WAL").fetchone(), ("wal",))
            for table in TABLES:
                db.execute(f"CREATE TABLE {table}(k INTEGER PRIMARY KEY, arrived INTEGER, "
                           "offered INTEGER, started INTEGER, finished INTEGER)")
            active = []
            try:
                for table in TABLES:
                    recv, send = ctx.Pipe(duplex=False)
                    proc = ctx.Process(target=_race, args=(path, table, signal, pair, send))
                    proc.start()
                    send.close()
                    active.append((proc, recv))
                for _ in range(16):
                    clear(db)
                    signal.wait()
                    signal.wait()
                    observed = [link.recv() for proc, link in active]
                    codes = [row[0] for row in observed]
                    rows = collect(db)
                    order = ""
                    for i in (0, 1):
                        CHECK.assertEqual(len(codes[i]), 16)
                        CHECK.assertEqual(len(rows[i]), 16)
                    for k, answers in enumerate(zip(*codes)):
                        CHECK.assertEqual(answers.count(0), 1)
                        first = answers.index(0)
                        CHECK.assertIn(answers[1-first], (sqlite3.SQLITE_BUSY, sqlite3.SQLITE_BUSY_SNAPSHOT))
                        order += str(first)
                        for i in [0, 1]:
                            tick = 8*k
                            began = tick + 2*int(i != first)
                            CHECK.assertEqual(rows[i][k], (k, tick, tick, began, began+1))
                    out.append(dict(order=order, codes=codes, rows=rows,
                                    digest=seal([row[1] for row in observed])))
                for proc, link in active:
                    proc.join(60)
                    CHECK.assertEqual(proc.exitcode, 0)
                CHECK.assertEqual(db.execute("PRAGMA integrity_check").fetchall(), [("ok",)])
            finally:
                for proc, link in active:
                    if proc.is_alive():
                        proc.kill()
                    proc.join(10)
                    proc.close()
                    link.close()
    return out
