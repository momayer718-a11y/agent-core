"""An independently scheduled writer. Every reply follows commit or rollback."""
from contextlib import closing, contextmanager
import multiprocessing as mp
import os
import sqlite3
from commit import SCHEMA, Ticket, _append, connect, current, transaction


def ensure(ok, detail):
    if not ok:
        raise ValueError(detail)


def setup(root, start, fault):
    v, n, g = start
    with closing(connect(root / "local")) as db:
        db.executescript(SCHEMA)
        with transaction(db, True):
            db.executemany("INSERT INTO jobs VALUES(?,?,?,?,1)",
                           [("a", v, n + int(fault == "wrong"), g), ("z", 1, 1, 1)])
    if fault == "external":
        with closing(connect(root / "receiver")) as db:
            db.execute("CREATE TABLE inbox(seq INTEGER PRIMARY KEY, units INTEGER)")


def intervene(db, event):
    with transaction(db, True):
        if event in ("peer", "other"):
            key = "a" if event == "peer" else "z"
            v, n, g, grant, done = current(db, key)
            if done:
                return "present"
            ensure(grant, "peer without authority")
            _append(db, Ticket(key, v, n, g), "peer")
        elif event in ("edit", "noise"):
            db.execute("UPDATE jobs SET revision=revision+1 WHERE target=?",
                       ("a" if event == "edit" else "z",))
        elif event in ("off", "on"):
            grant = int(event == "on")
            changed = db.execute("UPDATE jobs SET generation=generation+1,granted=? "
                                 "WHERE target='a' AND granted<>?", (grant, grant))
            ensure(changed.rowcount == 1, "bad grant transition")
        else:
            raise ValueError("unknown intervention")
    return "ok"


def handle(root, stage, payload):
    if stage == "receive":
        with closing(connect(root / "receiver")) as db, transaction(db, True):
            seq = db.execute("INSERT INTO inbox(units) VALUES(?)", (payload,)).lastrowid
        return [payload, seq]
    results = []
    with closing(connect(root / "local")) as db:
        for event in ([] if payload == "-" else payload.split("+")):
            try:
                status = intervene(db, event)
            except sqlite3.OperationalError as exc:
                if stage != "contest" or exc.sqlite_errorcode != sqlite3.SQLITE_BUSY:
                    raise
                status = "busy"
            ensure(not db.in_transaction, "reply before commit")
            results.append([event, status])
        n = db.execute("SELECT count(*) FROM history").fetchone()[0]
    return [results, n]


def worker(channel):
    channel.send(os.getpid())
    last = 0
    while True:
        message = channel.recv()
        if message is None:
            break
        seq, root, stage, payload = message
        ensure(seq == last + 1, "order at writer")
        result = handle(root, stage, payload)
        channel.send((seq, stage, result))
        last = seq
    channel.close()


@contextmanager
def writer():
    ctx = mp.get_context("spawn")
    parent, remote = ctx.Pipe()
    proc = ctx.Process(target=worker, args=(remote,))
    proc.start()
    remote.close()
    counter = 0

    def wait():
        ensure(parent.poll(30), "writer timeout")
        return parent.recv()

    def request(root, stage, payload):
        nonlocal counter
        counter += 1
        parent.send((counter, root, stage, payload))
        seq, returned_stage, result = wait()
        ensure((seq, returned_stage) == (counter, stage), "barrier reply mismatch")
        return result

    try:
        ensure(wait() == proc.pid and proc.pid != os.getpid(), "process separation")
        yield request
        parent.send(None)
        proc.join(30)
        ensure(proc.exitcode == 0, "worker failed")
    finally:
        parent.close()
        if proc.is_alive():
            proc.kill()
            proc.join()


def snapshot(root):
    with closing(connect(root / "local")) as db:
        ensure(db.execute("PRAGMA integrity_check").fetchall() == [("ok",)], "database")
        def rows(query):
            return [list(r) for r in db.execute(query)]
        state = dict(jobs=rows("SELECT * FROM jobs ORDER BY target"),
                     history=rows("SELECT * FROM history ORDER BY seq"),
                     effects=rows("SELECT * FROM effects ORDER BY seq"), inbox=[])
    if (root / "receiver").exists():
        with closing(connect(root / "receiver")) as db:
            state["inbox"] = [list(r) for r in db.execute("SELECT * FROM inbox ORDER BY seq")]
    return state
