"""Offline verification. Only disposable databases are written.

python -B verify.py
python -B verify.py --legacy PATH_TO_TRUSTED_AGENT_CORE_MODULE
"""

import argparse
import hashlib
import itertools
import json
import multiprocessing
import os
import sqlite3
import subprocess
import sys
import unittest
from collections import Counter
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import journal
import test_journal

HERE = Path(__file__).resolve().parent
check = unittest.TestCase()


def _event(kind: int, reverse: bool = False) -> dict:
    value = True if kind else 1
    if reverse:
        return {"part": [0, {"v": value}], "label": "合成"}
    return {"label": "合成", "part": [0, {"v": value}]}


def _model(state: tuple, count: int, key: str, kind: int) -> tuple:
    """Pure finite specification. State is an ordered tuple of (key, kind)."""
    if count > len(state):
        return "ahead", None, state
    if (key, kind) in state:
        return "replay", state.index((key, kind)) + 1, state
    if key in dict(state):
        return "different", None, state
    if count < len(state):
        return "stale", None, state
    return "append", count + 1, state + ((key, kind),)


def _sql(path: Path) -> list[dict]:
    rows = []
    if not path.exists():
        return rows
    with closing(sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)) as db:
        check.assertEqual(db.execute("PRAGMA integrity_check").fetchall(), [("ok",)])
        for seq, key, body, digest in db.execute(
                "SELECT seq, key, event, digest FROM corework_journal_v1 ORDER BY seq"):
            fields = [str(seq), key, body]
            check.assertEqual(hashlib.sha256("\n".join(fields).encode()).hexdigest(), digest)
            rows.append({"seq": seq, "key": key, "event": json.loads(body)})
    return rows


def _exact(value: object) -> str:
    # Ordinary Python equality would conflate True and 1.
    return json.dumps(value, ensure_ascii=True, sort_keys=True, allow_nan=False)


def _finite(root: Path) -> dict:
    keys = "ABC"
    kinds = (0, 1)
    actions = list(itertools.product(range(5), keys, kinds, (False, True)))
    counts = Counter()
    states = 0
    base = root / "base.sqlite"
    trial = root / "trial.sqlite"
    for size in range(len(keys) + 1):
        for order in itertools.permutations(keys, size):
            for types in itertools.product(kinds, repeat=size):
                state = tuple(zip(order, types))
                states += 1
                base.unlink(missing_ok=True)
                for n, (key, kind) in enumerate(state):
                    check.assertEqual(journal.append(base, n, key, _event(kind)), n + 1)
                original = base.read_bytes() if state else None
                for count, key, kind, reverse in actions:
                    label, want, after = _model(state, count, key, kind)
                    event = _event(kind, reverse)
                    if original is None:
                        trial.unlink(missing_ok=True)
                    else:
                        trial.write_bytes(original)  # closed, rollback-journal mode
                    try:
                        actual = journal.append(trial, count, key, event)
                        check.assertIs(type(actual), int)
                    except journal.Conflict:
                        actual = None
                    check.assertEqual(actual, want, (state, count, key, kind, reverse))
                    check.assertEqual(_exact(event), _exact(_event(kind)))
                    expected = [{"seq": i, "key": k, "event": _event(t)}
                                for i, (k, t) in enumerate(after, 1)]
                    check.assertEqual(_exact(journal.read(trial)), _exact(expected))
                    check.assertEqual(_exact(_sql(trial)), _exact(expected))
                    if after == state:
                        image = trial.read_bytes() if trial.exists() else None
                        check.assertEqual(image, original)
                    counts[label] += 1
    check.assertEqual((states, len(actions), sum(counts.values())), (79, 60, 4740))
    return {"states": states, "actions_per_state": len(actions), "outcomes": dict(counts)}


def _cli(root: Path) -> dict:
    path = root / "cli.sqlite"
    statuses = []

    def run(status, action, *args):
        result = subprocess.run([sys.executable, "-B", HERE / "example_cli.py",
                                 action, path, *args], text=True, capture_output=True, timeout=20)
        check.assertEqual(result.returncode, status)
        statuses.append(result.returncode)
        if status:
            check.assertEqual(result.stdout, "")
            check.assertTrue(result.stderr.strip())
            check.assertNotIn("hidden", result.stderr)
            return None
        check.assertEqual(result.stderr, "")
        return json.loads(result.stdout)

    check.assertEqual(run(0, "read"), [])
    for bad in ['{"hidden":{"x":1,"x":2}}', '{"hidden":NaN}', '{"hidden":1e999}', "[]", "{"]:
        run(2, "append", "0", "x", bad)
    check.assertFalse(path.exists())
    check.assertEqual(run(0, "append", "0", "x", '{"work":1}'), 1)
    check.assertEqual(run(0, "append", "1", "later", '{"work":2}'), 2)
    check.assertEqual(run(0, "append", "0", "x", '{"work":1}'), 1)
    run(3, "append", "2", "x", '{"hidden":1}')
    run(3, "append", "0", "other", '{"work":1}')
    check.assertEqual(run(0, "read"), _sql(path))
    path.write_bytes(b"damaged" * 100)
    run(4, "read")
    path.unlink()
    path = root / "absent" / "child.sqlite"
    run(5, "append", "0", "x", '{"work":1}')
    check.assertFalse(path.parent.exists())
    return {"exit_counts": dict(Counter(map(str, statuses)))}


def _lost_ack(root: Path) -> dict:
    path = root / "ack.sqlite"
    event = {"job": "item"}
    journal.append(path, 0, "same", event)
    journal.append(path, 1, "later", {"job": "other"})
    seq = journal.append(path, 0, "same", event)
    check.assertEqual(seq, 1)
    before = _sql(path)
    with check.assertRaises(journal.Conflict):
        journal.append(path, 0, "new", event)
    new_seq = journal.append(path, len(before), "new", event)
    after = _sql(path)
    check.assertEqual(new_seq, 3)
    check.assertEqual(after[:-1], before)
    check.assertEqual(after[0]["event"], after[2]["event"])
    return {"original_seq": seq, "rekey_seq": new_seq,
            "same_event_rows_before": sum(r["event"] == event for r in before),
            "same_event_rows_after": sum(r["event"] == event for r in after)}


def _spill_child(path: Path) -> None:
    connect = sqlite3.connect

    def tiny_cache(*args, **kwargs):
        db = connect(*args, **kwargs)
        db.execute("PRAGMA journal_mode=DELETE")
        db.execute("PRAGMA cache_size=4")
        db.execute("PRAGMA cache_spill=ON")

        def stop(sql):
            if sql.strip().upper() == "COMMIT" and db.in_transaction and db.total_changes == 1:
                os._exit(73)

        db.set_trace_callback(stop)
        return db

    with patch.object(sqlite3, "connect", tiny_cache):
        journal.append(path, 1, "large", {"x": "v" * (1024 * 1024)})


def _spill(root: Path) -> dict:
    path = root / "spill.sqlite"
    journal.append(path, 0, "a", {"n": 1})
    old = _sql(path)
    start = path.stat().st_size
    child = multiprocessing.get_context("spawn").Process(target=_spill_child, args=(path,))
    child.start()
    try:
        child.join(30)
        check.assertEqual(child.exitcode, 73)
    finally:
        if child.is_alive():
            child.kill()
            child.join(10)
        child.close()
    check.assertGreater(path.stat().st_size, start)
    rollback = Path(str(path) + "-journal")
    check.assertTrue(rollback.exists())
    images = path.read_bytes(), rollback.read_bytes()
    try:
        check.assertEqual(journal.read(path), old)
        outcome = "old_snapshot"
    except sqlite3.OperationalError as exc:
        check.assertEqual(exc.sqlite_errorcode & 255, sqlite3.SQLITE_READONLY)
        outcome = exc.sqlite_errorname
    check.assertEqual((path.read_bytes(), rollback.read_bytes()), images)
    event = {"x": "v" * (1024 * 1024)}
    seq = journal.append(path, 1, "large", event)
    check.assertEqual(seq, 2)
    check.assertEqual(_sql(path), old + [{"seq": 2, "key": "large", "event": event}])
    check.assertEqual(journal.read(path), _sql(path))
    return {"uncommitted_spill": True, "read_before_recovery": outcome, "retry_seq": seq}


def _unit() -> int:
    suite = unittest.defaultTestLoader.loadTestsFromModule(test_journal)
    result = suite.run(unittest.TestResult())
    if not result.wasSuccessful():
        raise RuntimeError("\n".join(message for _, message in result.errors + result.failures))
    check.assertFalse(result.skipped)
    check.assertEqual(result.testsRun, 12)
    return result.testsRun


def verify(legacy: Path | None = None) -> dict:
    """Recompute the observations. The optional live legacy check needs its own source."""
    with TemporaryDirectory() as name:
        root = Path(name).resolve()
        results = {"unit_tests": _unit(), "model": _finite(root), "cli": _cli(root),
                   "lost_ack": _lost_ack(root), "crash": _spill(root)}
    stored = json.loads((HERE / "RESULTS.json").read_text(encoding="utf-8"))
    # SQLite builds can differ on access to a hot journal. Check the actual
    # safety property above and report the observed response, never forge it.
    check.assertEqual(stored["crash"]["read_before_recovery"], "SQLITE_READONLY_ROLLBACK")
    stored["crash"]["read_before_recovery"] = results["crash"]["read_before_recovery"]
    check.assertEqual(stored, results)
    if legacy is not None:
        import check_store
        measured = check_store.verify(legacy)
        check.assertEqual(measured, json.loads((HERE / "STORE.json").read_text(encoding="utf-8")))
        results["legacy"] = measured
    return results


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--legacy", type=Path, help="explicitly trusted local agent_core.py")
    print(json.dumps(verify(parser.parse_args().legacy), sort_keys=True, indent=2))
