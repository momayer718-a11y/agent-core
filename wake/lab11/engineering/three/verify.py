"""Replay this directory offline with the standard library. No files are written."""

from io import StringIO
import json
from pathlib import Path
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
sys.path.insert(0, str(ROOT))

import audit
import check_notices
import test_notices

ENTRY = """import runpy, sys
sys.path.insert(0, ".")
sys.argv = sys.argv[1:]
runpy.run_path(sys.argv[0], run_name="__main__")
"""


def require(value, label):
    if not value:
        raise AssertionError(label)


def original(name):
    return (ROOT / name).read_bytes()


def replay(source, target=None, *args, payload=b"", log=None):
    opt = ["-O"] if sys.flags.optimize else []
    cmd = [sys.executable, "-B", "-I", "-S", "-X", "utf8", *opt, "-c", ENTRY, source, *args]
    child = subprocess.run(cmd, input=payload, capture_output=True, cwd=ROOT, timeout=900)
    require(child.returncode == 0, (source, child.stderr[-1200:]))
    require(child.stderr == (original(log) if log else b""), (source, "log mismatch"))
    if target:
        require(child.stdout == original(target), (source, target, "different bytes"))
    return child.stdout


def notices():
    suite = unittest.defaultTestLoader.loadTestsFromModule(test_notices)
    buffer = StringIO()
    result = unittest.TextTestRunner(stream=buffer).run(suite)
    require(result.testsRun == 11 and not result.skipped and result.wasSuccessful(), buffer.getvalue())
    example = check_notices.parse(replay("example.py").decode("utf-8"))
    require([x["state"] for x in example] == ["hold", "pass", "unknown"], "example")
    cases = check_notices.snapshots()
    encoded = (json.dumps(cases, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
    require(encoded == original("examples.json"), "case bytes")
    require(check_notices.run() == (8, 15000), "notice replay")
    print("OK: 11 tests, 8 fresh processes, example and 15000 notice screens", flush=True)


def refuse_wrong_counts():
    # Regression check for the unit error found while preparing the audit.
    row = json.loads(original("first.json"))["sites"]["seats"]["scores"]["000000"][0]
    audit.balances(row)
    damaged = list(row)
    damaged[audit.FIELDS.index("remaining")] = 4284
    try:
        audit.balances(damaged)
    except AssertionError as err:
        require(str(err) == "original wrong", "unexpected failure")
    else:
        raise AssertionError("audit accepted inconsistent totals")


def research():
    old = replay("table.py", "tables.json")
    replay("policy.py", "early.json", "plain", payload=old)
    replay("policy.py", "joint.json", "joint", payload=old)
    replay("partitions.py", "scopes.json", payload=old)
    print("OK: old history and all three pre-recorded books rebuilt before outcomes", flush=True)
    replay("first.py", "first.json")
    replay("side.py", "side.json")
    replay("timing.py", "timing.json", log="journal.jsonl")
    replay("stress.py", "stress.json")
    print("OK: both plants, all orders, 12 clocks, 44 log events, stale and missing records", flush=True)
    replay("audit.py", "audit.json")
    refuse_wrong_counts()
    print("OK: independent counts, all matched controls and a damaged-score rejection", flush=True)


if __name__ == "__main__":
    notices()
    research()
    print("OK")
