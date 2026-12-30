"""Real buffered output, process interruption, and blocking on a local pipe."""

import io
import json
import os
import sqlite3
import subprocess
import sys
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

CHECK = TestCase()
SIZES = (1, 257)
CUTS = ("in_buffer", "flushed", "read_only", "committed", "normal")


def _send(fd, n, cut):
    with io.BufferedWriter(io.FileIO(fd, "wb"), buffer_size=4096) as outgoing:
        CHECK.assertEqual(outgoing.write(b"Q" * n), n)
        os.write(1, b"W")  # Instrument the return of write, independently of the data pipe.
        if cut == "in_buffer":
            os._exit(41)
        outgoing.flush()
        if cut == "flushed":
            os._exit(42)


def _receive(fd, n, cut, database):
    with io.FileIO(fd, "rb") as incoming:
        body = incoming.readall()
    if not body:
        return
    CHECK.assertEqual(body, b"Q" * n)
    os.write(1, b"R")  # A measurement mark. The actual acknowledgment is A.
    with closing(sqlite3.connect(database, isolation_level=None)) as db:
        db.execute("BEGIN IMMEDIATE")
        db.execute("INSERT INTO items VALUES(1, ?)", (body,))
        if cut == "read_only":
            os._exit(43)
        db.execute("COMMIT")
        if cut == "committed":
            os._exit(44)
    os.write(1, b"A")


def _drain(fd, count):
    while count:
        block = os.read(fd, min(8192, count))
        if not block or block != b"x" * len(block):
            raise RuntimeError("invalid or missing pipe contents")
        count -= len(block)
    os.close(fd)


def _command(action, fd, *args):
    return [sys.executable, "-I", "-B", "-S", str(Path(__file__).resolve()),
            action, str(fd), *map(str, args)]


def _run(action, fd, *args):
    proc = subprocess.run(_command(action, fd, *args), pass_fds=(fd,), capture_output=True,
                          timeout=60, stdin=subprocess.DEVNULL)
    CHECK.assertEqual(proc.stderr, b"")
    return proc


def _case(n, cut):
    with TemporaryDirectory() as temp:
        path = Path(temp) / "inbox.sqlite"
        with closing(sqlite3.connect(path, isolation_level=None)) as db:
            db.execute("CREATE TABLE items(k INTEGER PRIMARY KEY, body BLOB NOT NULL)")
        read, write = os.pipe()
        try:
            # Both sizes fit in a fresh pipe. The receiving process starts even
            # if the sender exited without flushing. It has no copy of write.
            sender = _run("send", write, n, cut)
            os.close(write)
            write = None
            receiver = _run("receive", read, n, cut, path)
        finally:
            if write is not None:
                os.close(write)
            os.close(read)
        CHECK.assertEqual(sender.returncode, {"in_buffer": 41, "flushed": 42}.get(cut, 0))
        CHECK.assertEqual(receiver.returncode, {"read_only": 43, "committed": 44}.get(cut, 0))
        CHECK.assertEqual(sender.stdout, b"W")
        CHECK.assertIn(receiver.stdout, (b"", b"R", b"RA"))
        with closing(sqlite3.connect(path, isolation_level=None)) as db:
            got = db.execute("SELECT k,body FROM items").fetchall()
            CHECK.assertIn(got, ([], [(1, b"Q"*n)]))
            CHECK.assertEqual(db.execute("PRAGMA integrity_check").fetchone()[0], "ok")
        return {"size": n, "cut": cut, "write_returned": sender.stdout == b"W",
                "reader_got_bytes": b"R" in receiver.stdout, "committed": bool(got),
                "ack": b"A" in receiver.stdout}


def _pressure(n):
    read, write = os.pipe()
    try:
        os.set_blocking(write, False)
        total = 0
        for unit in (4096, n):
            data = b"x" * unit
            while True:
                try:
                    taken = os.write(write, data)
                except BlockingIOError:
                    break
                if not taken:
                    raise RuntimeError("no write progress")
                total += taken
        CHECK.assertGreater(total, 0)
        with CHECK.assertRaises(BlockingIOError):
            os.write(write, b"x" * n)
        CHECK.assertEqual(_run("drain", read, total).returncode, 0)
        CHECK.assertEqual(os.write(write, b"x" * n), n)
        os.close(write)
        write = None
        CHECK.assertEqual(_run("drain", read, n).returncode, 0)
        CHECK.assertEqual(os.read(read, 1), b"")
        return {"size": n, "would_block": True, "after_drain": True, "read_back": True}
    finally:
        if write is not None:
            os.close(write)
        os.close(read)


def run():
    return {"cuts": [_case(n, cut) for n in SIZES for cut in CUTS],
            "pressure": [_pressure(n) for n in SIZES]}


if __name__ == "__main__":
    if len(sys.argv) == 1:
        print(json.dumps(run(), sort_keys=True, indent=2))
    else:
        action, fd, n, *rest = sys.argv[1:]
        {"send": _send, "receive": _receive, "drain": _drain}[action](int(fd), int(n), *rest)
