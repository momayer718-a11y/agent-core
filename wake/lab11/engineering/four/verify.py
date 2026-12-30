"""Offline, read-only verification using only this directory and the standard library."""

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
import screen_test
import test_sourceview

ENTRY = """import runpy, sys
sys.path.insert(0, ".")
sys.argv = sys.argv[1:]
runpy.run_path(sys.argv[0], run_name="__main__")
"""


def check(value, reason):
    if not value:
        raise AssertionError(reason)


def data(name):
    return (ROOT / name).read_bytes()


def replay(source, output=None, log=None):
    flags = ["-O"] if sys.flags.optimize else []
    cmd = [sys.executable, "-B", "-I", "-S", "-X", "utf8", *flags, "-c", ENTRY, source]
    p = subprocess.run(cmd, cwd=ROOT, input=b"", capture_output=True, timeout=900)
    check(p.returncode == 0, (source, p.stderr[-1500:]))
    check(p.stderr == (data(log) if log else b""), (source, "unexpected log"))
    if output is not None:
        check(p.stdout == data(output), (source, output, "different bytes"))
    return p.stdout


def test_rendering():
    suite = unittest.defaultTestLoader.loadTestsFromModule(test_sourceview)
    captured = StringIO()
    result = unittest.TextTestRunner(stream=captured).run(suite)
    check(result.testsRun == 12 and not result.skipped and result.wasSuccessful(),
          captured.getvalue())
    rows = screen_test.read_screen(replay("example.py").decode("utf-8"))
    check([r[1] for r in rows] == ["incomplete", "multiple", "unique", "conflict", "empty"],
          "example states")
    check(screen_test.check() == (8, 57624), "screen coverage")
    print("OK 12 unit tests, example, 8 fresh replays and 57624 screen combinations", flush=True)


def expect_rejection(call, *args):
    try:
        call(*args)
    except AssertionError:
        return
    raise AssertionError("inconsistent data passed the independent check")


def test_audit():
    # Changes live only in these in-memory copies. No stored evidence is updated.
    counts = json.loads(data("main.json"))["queue"]
    counts["methods"]["point"]["rotating_slow"]["first_caught"] //= 12
    expect_rejection(audit.compare, counts, audit.count("queue", 4, "nominal"), "damaged")
    events = [json.loads(line) for line in data("log.jsonl").splitlines()]
    early = next(r for r in events if r["kind"] == "queue" and r["case"] == "late"
                 and r.get("method") == "point" and r["at"] == 30)
    check(early["seen"][1] is None, "strict clock")
    early["seen"][1] = [6, 10, 30]
    expect_rejection(audit.check_journal, events)


def main():
    test_rendering()
    replay("oldgen.py", "old.json")
    replay("experiment.py", "dev.json")
    replay("holdout.py", "main.json")
    print("OK old tables, both mechanisms, development and holdout outcomes", flush=True)
    replay("boundary.py", "controls.json", "log.jsonl")
    replay("cards.py", "cards.json")
    print("OK eight controls per mechanism, paired worlds, 206 events and capacity tables",
          flush=True)
    audit_result = json.loads(replay("audit.py", "audit.json"))
    check(audit_result["matched_values"] == 13197 and audit_result["journal_events"] == 206,
          "audit coverage")
    test_audit()
    print("OK independent field checks and rejection of wrong units and premature evidence",
          flush=True)
    print("OK")


if __name__ == "__main__":
    main()
