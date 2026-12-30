"""Optional compatibility test. Load only an explicitly trusted agent_core.py."""

import argparse
import importlib.util
import json
import sqlite3
import subprocess
import sys
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

import journal

_cli = Path(__file__).with_name("example_cli.py").resolve()
_tables = ("batches", "calls", "events", "provider_receipts")
check = TestCase()


def _snapshot(path: Path) -> dict:
    with closing(sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)) as db:
        db.execute("BEGIN")
        return {name: db.execute(f"SELECT * FROM {name} ORDER BY rowid").fetchall()
                for name in _tables}


def _command(path: Path, action: str, *args: str, status: int = 0):
    proc = subprocess.run([sys.executable, "-B", _cli, action, path, *args],
                          capture_output=True, text=True, timeout=30)
    check.assertEqual(proc.returncode, status)
    if status:
        check.assertEqual(proc.stdout, "")
        check.assertTrue(proc.stderr.strip())
        return None
    check.assertEqual(proc.stderr, "")
    return json.loads(proc.stdout)


def _exercise(old, root: Path, first: str) -> dict:
    path = root / "agent-core.sqlite"
    spec = {"budget": 10, "timeout": 600, "concurrency": 1, "roles": {"sum": "reader"}}
    req = {"stage": "sum", "slot": "sample", "revision": 1, "page": 0}
    seed = ("0", "one", '{"part":1}')
    next_entry = ("1", "two", '{"part":2}')
    rows = [{"key": "one", "seq": 1, "event": {"part": 1}}]
    if first == "journal":
        check.assertEqual(_command(path, "append", *seed), 1)

    store = old.Store(root)
    check.assertEqual(store.path, path.resolve())
    check.assertTrue(store.create("case", spec))
    store.change("case", "start")
    attempt, cached = store.claim("case", spec, req, "local", 3)
    check.assertIsNone(cached)
    check.assertTrue(attempt)
    check.assertEqual(store.get("case")["held"], 3)
    before = _snapshot(path)
    if first == "store":
        check.assertEqual(_command(path, "read"), [])
        check.assertEqual(_command(path, "append", *seed), 1)
    check.assertEqual(journal.read(path), rows)
    check.assertEqual(_snapshot(path), before)

    # Hold a real Store reservation for the entire CLI call. Its default
    # SQLite busy timeout must surface as an I/O error, not a stale request.
    with store.tx():
        check.assertEqual(_command(path, "read"), rows)
        _command(path, "append", *next_entry, status=5)
    check.assertEqual(journal.read(path), rows)
    check.assertEqual(_command(path, "append", *next_entry), 2)
    rows.append({"key": "two", "seq": 2, "event": {"part": 2}})
    check.assertEqual(_command(path, "append", *seed), 1)
    _command(path, "append", "0", "wrong", '{"part":3}', status=3)
    check.assertEqual(_snapshot(path), before)

    # Reopen in both directions. Legacy receipt IDs and times stay local.
    body = {"attempt": attempt, "input": old.sha(req), "model": "local",
            "cost": 2, "input_tokens": 0, "output_tokens": 0, "output": 3}
    store = old.Store(root)
    check.assertTrue(store.settle("case", attempt, body))
    store = old.Store(root)
    check.assertFalse(store.settle("case", attempt, body))
    check.assertEqual(store.claim("case", spec, req, "local", 3), (None, 3))
    check.assertEqual(store.pending("case"), [])
    store.change("case", "finish")
    state = store.get("case")
    check.assertEqual((state["state"], state["used"], state["held"]), ("finished", 2, 0))
    check.assertEqual(_command(path, "read"), rows)
    after = _snapshot(path)
    check.assertEqual([r[2] for r in after["events"]],
                      ["planned", "running", "claimed", "settled", "finished"])
    check.assertEqual(journal.append(path, 2, "three", {"part": 3}), 3)
    check.assertEqual(_snapshot(path), after)
    with closing(sqlite3.connect(path)) as db:
        check.assertEqual(db.execute("PRAGMA integrity_check").fetchall(), [("ok",)])
    return {"old_events": len(after["events"]), "new_rows": len(journal.read(path)),
            "used": state["used"], "held": state["held"], "state": state["state"],
            "locked_append_exit": 5, "recovered_seq": 2}


def verify(source: Path) -> dict:
    """Exercise the supplied trusted legacy implementation in fresh directories."""
    spec = importlib.util.spec_from_file_location("legacy_ledger", source.resolve(strict=True))
    if spec is None or spec.loader is None:
        raise ValueError("expected a trusted Python module")
    old = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(old)
    results = {}
    for first in ("store", "journal"):
        with TemporaryDirectory() as name:
            results[first + "_first"] = _exercise(old, Path(name).resolve(), first)
    return results


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path, help="trusted agent_core.py")
    print(json.dumps(verify(parser.parse_args().source), sort_keys=True))
