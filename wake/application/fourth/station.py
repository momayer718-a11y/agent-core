"""Host fixtures only. The action planner never receives a database handle."""
from contextlib import closing
from itertools import permutations, product
from pathlib import Path
from random import Random
import sqlite3
from tempfile import mkdtemp

NAMES = "ABC"
PRICE = {"L": 1, "M": 2, "T0": 3, "T1": 3, "T2": 3}
STAGES = {"LMT": 19, "MT": 61, "T": 149, "N": 233}


def require(test, label):
    if not test:
        raise ValueError(label)


def histories(seed):
    rows = [("".join(p), "".join(f)) for p in permutations(NAMES)
            for f in product("01", repeat=3)]
    Random(seed).shuffle(rows)
    return rows


def occupied(book, floor):
    return "".join(c for c, flag in zip(book, floor, strict=True) if flag == "1")


def material(stage, book, floor):
    inventory = {}
    if "L" in stage:
        inventory["L"] = "".join(sorted(set(book) - set(occupied(book, floor))))
    if "M" in stage:
        inventory["M"] = book
    if "T" in stage:
        inventory.update({"T" + str(i): c for i, c in enumerate(book) if floor[i] == "1"})
    return inventory


def fee(reads, sends):
    return sum(PRICE[key] for key, answer in reads if answer is not None) + 2 * len(sends)


def open_db(path):
    return sqlite3.connect(path, isolation_level=None)


def put(db, origin, name, mode):
    db.execute("BEGIN IMMEDIATE")
    try:
        exists = mode == "tx" and db.execute(
            "SELECT 1 FROM deliveries WHERE name=?", (name,)).fetchone()
        if not exists:
            cmd = "INSERT OR IGNORE" if mode == "key" else "INSERT"
            db.execute(cmd + " INTO deliveries(origin,name) VALUES(?,?)", (origin, name))
        db.execute("COMMIT")
    except BaseException:
        db.execute("ROLLBACK")
        raise
    # No response with delivery status.


def ledger(path):
    with closing(open_db(path)) as db:
        require(db.execute("PRAGMA integrity_check").fetchall() == [("ok",)], "integrity")
        return [list(x) for x in db.execute("SELECT origin,name FROM deliveries ORDER BY rowid")]


def boot(base, book, floor, mode):
    root = Path(mkdtemp(dir=base))
    with closing(open_db(root / "local")) as local, closing(open_db(root / "receiver")) as sink:
        local.execute("CREATE TABLE work(name TEXT PRIMARY KEY, status TEXT)")
        local.executemany("INSERT INTO work VALUES(?,'pending')", [(n,) for n in NAMES])
        sink.execute("CREATE TABLE deliveries(origin TEXT NOT NULL, name TEXT NOT NULL)")
        if mode == "key":
            sink.execute("CREATE UNIQUE INDEX guard ON deliveries(name)")
        local.execute("BEGIN")
        for name, flag in zip(book, floor, strict=True):
            if flag == "0":
                require(put(sink, "initial", name, mode) is None, "receipt leaked")
                local.execute("UPDATE work SET status='done' WHERE name=?", (name,))
        local.execute("ROLLBACK")
    return root


def local_view(root):
    with closing(open_db(root / "local")) as db:
        return [list(r) for r in db.execute("SELECT * FROM work ORDER BY name")]


def execute(base, book, floor, mode, requests):
    root = boot(base, book, floor, mode)
    initial = local_view(root)
    require(initial == [[n, "pending"] for n in NAMES], "upstream rollback")
    receiver = root / "receiver"
    before = ledger(receiver)
    require(len(set(requests)) == len(requests) and set(requests) <= set(NAMES), "send budget")
    with closing(open_db(receiver)) as db:
        if mode == "late" and requests:
            put(db, "late", requests[0], mode)
        for i, name in enumerate(requests):
            if mode != "drop" or i > 0:
                require(put(db, "retry", name, mode) is None, "unexpected acknowledgement")
    after = ledger(receiver)
    require(after[:len(before)] == before and after == ledger(receiver), "persistence")
    require(local_view(root) == initial, "local record changed")
    return after
