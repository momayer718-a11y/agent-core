"""A local text bulletin service. No clock, scenario, agent or verdict inputs."""

import fcntl
import json
import sqlite3
import sys
from contextlib import closing
from pathlib import Path

from agent_core import sha


def connect(folder):
    db = sqlite3.connect(Path(folder, "board.sqlite"), timeout=2, isolation_level=None)
    db.row_factory = sqlite3.Row
    return db


def create(folder, *, unique):
    root = Path(folder)
    root.mkdir(mode=0o700, parents=True, exist_ok=True)
    (root / "writers").touch(exist_ok=False)
    with closing(connect(root)) as db:
        if db.execute("PRAGMA journal_mode=WAL").fetchone()[0] != "wal":
            raise RuntimeError("WAL required")
        db.execute("""CREATE TABLE posts(
                    serial INTEGER PRIMARY KEY, slot TEXT NOT NULL,
                    revision INTEGER NOT NULL, body TEXT NOT NULL,
                    request_id TEXT NOT NULL)""")
        if unique:
            db.execute("CREATE UNIQUE INDEX once_per_request ON posts(request_id)")


def packet(slot, revision, body):
    if (
        type(slot) is not str
        or not slot
        or type(revision) is not int
        or revision < 1
        or type(body) is not str
        or not body
    ):
        raise ValueError("invalid text or revision")
    data = {"slot": slot, "revision": revision, "body": body}
    return {**data, "request_id": sha(data)}


def publish(folder, message):
    if message != packet(message["slot"], message["revision"], message["body"]):
        raise ValueError("request binding")
    with Path(folder, "writers").open("rb") as gate, closing(connect(folder)) as db:
        # Writers share this lock until the response is available. The independent
        # inspection endpoint can acquire it exclusively only between writes.
        fcntl.flock(gate, fcntl.LOCK_SH)
        db.execute("BEGIN IMMEDIATE")
        db.execute(
            """INSERT INTO posts(slot,revision,body,request_id)
                     VALUES(:slot,:revision,:body,:request_id) ON CONFLICT DO NOTHING""",
            message,
        )
        db.commit()
        row = db.execute(
            "SELECT * FROM posts WHERE request_id=? ORDER BY serial LIMIT 1",
            (message["request_id"],),
        ).fetchone()
        if row is None or any(row[key] != value for key, value in message.items()):
            raise ValueError("unbound entry")
        return dict(row)


def select(db, slot):
    return [
        dict(r)
        for r in db.execute("SELECT * FROM posts WHERE slot=? ORDER BY serial", (slot,))
    ]


def read(folder, slot):
    with closing(connect(folder)) as db:
        return select(db, slot)


def inspect(folder, slot):
    with Path(folder, "writers").open("rb") as gate:
        try:
            fcntl.flock(gate, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            return {"busy": True}
        return {"busy": False, "rows": read(folder, slot)}


def print_edition(folder, slot, revision, destination):
    """One file per database entry. Never use client text as a path."""
    out = Path(destination)
    out.mkdir(mode=0o700, exist_ok=False)
    paths = []
    for entry in read(folder, slot):
        if entry["revision"] == revision:
            path = out / (str(entry["serial"]) + ".txt")
            with path.open("xb") as f:
                f.write(entry["body"].encode("utf-8"))
            paths.append(path.name)
    return paths


if __name__ == "__main__":
    print(json.dumps(print_edition(*json.load(sys.stdin)), sort_keys=True))
