"""Run in a clean, read-only copy of this directory. Standard library only."""

from copy import deepcopy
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
import test_pairview

ENTRY = """import runpy, sys
sys.path.insert(0, ".")
sys.argv = sys.argv[1:]
runpy.run_path(sys.argv[0], run_name="__main__")
"""


def require(ok, detail):
    if not ok:
        raise AssertionError(detail)


def data(name):
    return (ROOT/name).read_bytes()


def replay(script, output=None, journal=None):
    mode = ["-O"] if sys.flags.optimize else []
    cmd = [sys.executable, "-B", "-I", "-S", "-X", "utf8", *mode, "-c", ENTRY, script]
    job = subprocess.run(cmd, input=b"", capture_output=True, cwd=ROOT, timeout=1800)
    require(job.returncode == 0, (script, job.stderr[-1400:]))
    require(job.stderr == (data(journal) if journal else b""), (script, "log comparison"))
    if output:
        require(job.stdout == data(output), (script, "output comparison"))
    return job.stdout


def check_display():
    stream = StringIO()
    suite = unittest.defaultTestLoader.loadTestsFromModule(test_pairview)
    test = unittest.TextTestRunner(stream=stream).run(suite)
    require(test.wasSuccessful() and not test.skipped and test.testsRun == 12, stream.getvalue())
    rows = screen_test.read_screen(replay("example.py").decode("utf-8"))
    require([(r["side"], r["after"]-r["before"], r["tail_delta"], r["slower"]) for r in rows]
            == [("east", -3, -2, []), ("west", -2, 1, ["w.2"])], "example")
    require(screen_test.run() == (8, 57624), "screen coverage")
    print("OK 12 unit tests, example, 8 cold replays and 57624 projections", flush=True)


def reject_change(row, expected, path):
    try:
        audit.compare(row, expected, "witness")
    except AssertionError as failure:
        require(failure.args[0][0] == "witness/"+path, (path, "unexpected rejection"))
        return
    raise AssertionError("accepted damaged evidence")


def check_omissions():
    # The independent schedule derivation uses the arrival masks alone.
    m = audit.Model((0,)*6, (0, 1)*3, 0, 3)
    selected = m.strategy(m.old["away"])
    plans = {k: audit.orbit(m, selected, field)[0] for field, k in enumerate(("gross", "inside"))}
    expected = audit.journal(m, 0, "all_clear", plans)
    records = [json.loads(line) for line in data("notes.jsonl").splitlines()]
    seen = next(r for r in records if r["tag"] == "all_clear")
    audit.compare(seen, expected, "witness")
    edited = deepcopy(seen)
    right = edited["runs"]["gross"][0][1][0]
    require(right[1] == right[0]+1, "one outside tick expected")
    right[1] = right[0]
    reject_change(edited, expected, "runs/gross/0/1/0/1")
    edited = deepcopy(seen)
    edited["runs"]["inside"][-1][1].pop()
    reject_change(edited, expected, "runs/inside/7/1")


def main():
    check_display()
    replay("dev.py", "dev.json")
    replay("holdout.py", "main.json")
    print("OK both machines, 512 development and 8192 held-out cases each, all controls", flush=True)
    replay("bridge.py", "exchange.json", "notes.jsonl")
    print("OK eight handoffs, complete orbits, six job histories and equal-prefix pairs", flush=True)
    answer = json.loads(replay("audit.py", "audit.json"))
    require(answer["fields"] == 14870 and len(answer["detailed_cases"]) == 6, "audit size")
    check_omissions()
    print("OK 14870 independent checks, rejected one removed wait and a dropped final job",
          flush=True)
    print("OK")


if __name__ == "__main__":
    main()
