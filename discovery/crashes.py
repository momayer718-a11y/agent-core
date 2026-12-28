"""Abrupt local process loss across an append-only external effect.

Every run uses a new temporary directory. There is no real provider.
"""

import json
import os
import sqlite3
import subprocess
import sys
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from agent_core import Store, sha

SPEC = {"roles": {"post": "sender"}, "concurrency": 1, "timeout": 30, "budget": 10}
REQUEST = {
    "stage": "post",
    "slot": "one",
    "revision": 0,
    "page": 0,
    "artifact": "sample-v1",
}
POINTS = ("claimed", "appended", "settled", "closed")
MODES = ("retry", "hold", "lookup", "idempotent")


def receiver(root, attempt=None, dedupe=False):
    with closing(sqlite3.connect(root / "independent.sqlite")) as sink:
        sink.execute("CREATE TABLE IF NOT EXISTS effects(id TEXT, payload TEXT)")
        sink.execute("BEGIN IMMEDIATE")
        if attempt and (
            not dedupe
            or not sink.execute(
                "SELECT 1 FROM effects WHERE id=?", (attempt,)
            ).fetchone()
        ):
            sink.execute("INSERT INTO effects VALUES (?,?)", (attempt, sha(REQUEST)))
        sink.commit()
        return sink.execute("SELECT id,payload FROM effects").fetchall()


def receipt(attempt):
    return {
        "attempt": attempt,
        "input": sha(REQUEST),
        "model": "local",
        "output": "ok",
        "cost": 2,
        "input_tokens": 0,
        "output_tokens": 0,
    }


def send(root, point):
    ledger = Store(root)
    ledger.create("send", SPEC)
    ledger.change("send", "start")
    attempt, _ = ledger.claim("send", SPEC, REQUEST, "local", 4)
    if point == "claimed":
        os._exit(42)
    receiver(root, attempt)
    if point == "appended":
        os._exit(42)
    ledger.settle("send", attempt, receipt(attempt))
    if point == "settled":
        os._exit(42)
    ledger.change("send", "finish")
    os._exit(42)


def recover(root, mode):
    ledger = Store(root)
    pending = ledger.pending("send")
    if pending:
        with patch("agent_core.time.time", return_value=pending[0]["deadline"] + 1):
            ledger.sweep("send")
        attempt = pending[0]["attempt"]
        if mode == "retry":
            receiver(root, attempt)
        if mode == "idempotent":
            receiver(root, attempt, dedupe=True)
        if mode != "hold" and (attempt, sha(REQUEST)) in receiver(root):
            ledger.settle("send", attempt, receipt(attempt), reconcile=True)
            ledger.change("send", "resume")
    if ledger.get("send")["state"] == "running":
        ledger.change("send", "finish")
    job = ledger.get("send")
    return {
        "state": job["state"],
        "effects": len(receiver(root)),
        "held": job["held"],
        "used": job["used"],
    }


def study():
    results = {}
    for point in POINTS:
        for mode in MODES:
            with TemporaryDirectory() as folder:
                root = Path(folder)
                proc = subprocess.run(
                    [sys.executable, "-B", "-m", "discovery.crashes", folder, point],
                    cwd=Path(__file__).resolve().parents[1],
                    timeout=20,
                    check=False,
                )
                if proc.returncode != 42:
                    raise RuntimeError("fault not reached")
                first = recover(root, mode)
                if first != recover(root, mode):
                    raise RuntimeError("unstable recovery")
                results[point + "/" + mode] = first
    return results


if __name__ == "__main__":
    if len(sys.argv) == 3:
        send(Path(sys.argv[1]), sys.argv[2])
    else:
        print(json.dumps(study(), indent=2))
