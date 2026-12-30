"""Rebuild the full synthetic record from this directory. Standard library only."""

import doctest
import json
from pathlib import Path
import subprocess
import sys
import unittest

import audit
import exposure
import first
import holdout
import independent
import remedy
import second
import trial

HERE = Path(__file__).resolve().parent


def check(ok, problem):
    if not ok:
        raise AssertionError(problem)


def compare(filename, data):
    check((HERE / filename).read_bytes() == data, "record mismatch: " + filename)


def summary(name, value):
    compare(name + ".json", (json.dumps(value, indent=2, sort_keys=True) + "\n").encode("ascii"))


def tests():
    cases = ["test_exposure", "test_trial", "test_window", "test_holdout", "test_packet", "test_independent"]
    suite = unittest.defaultTestLoader.loadTestsFromNames(cases)
    status = unittest.TextTestRunner(verbosity=1).run(suite)
    check(status.wasSuccessful() and not status.skipped and status.testsRun == 29, "unit tests")
    examples = doctest.testmod(exposure)
    check(examples.failed == 0 and examples.attempted == 3, "examples")

    # Fresh interpreter for each supplied snapshot. Recheck after restoring one input.
    script = """
import json, sys
sys.path.insert(0, ".")
from exposure import affected
try:
    print(json.dumps(affected(*json.load(sys.stdin))))
except ValueError:
    print("null")
"""
    ways = {"hot": [], "standby": [], "io": [], "stage": [["hot", "io"], ["standby"]], "out": [["stage"]]}
    bad = dict(ways, stage=[["hot"], ["out"]])
    for plan, suspects, expected in (
        (ways, ["hot"], ["hot"]),
        (ways, ["standby", "hot"], ["hot", "out", "stage", "standby"]),
        (ways, ["hot", "standby"], ["hot", "out", "stage", "standby"]),
        (ways, ["hot"], ["hot"]),
        (bad, [], None),
        (dict(ways, stage=[[]]), [], None),
    ):
        process = subprocess.run([sys.executable, "-IBS", "-c", script], cwd=HERE,
                                 input=json.dumps([plan, suspects]), capture_output=True, text=True, check=True)
        check(not process.stderr and json.loads(process.stdout) == expected, "fresh process")
    print("29 tests, 3 examples and 6 fresh snapshots passed", flush=True)


def engineering():
    result = audit.measure()
    summary("audit", result)
    totals = [sum(r[key] for r in result["census"]) for key in ("plans", "snapshots", "cycles_checked")]
    check(totals == [30176, 482278, 452], "enumeration")
    print("482278 snapshots, cycle census and depth/width checks passed", flush=True)


def research():
    runs = events = count = 0
    for name in ("first", "second", *holdout.MODES, *remedy.TREATMENTS):
        if name in ("first", "second"):
            totals, rows = (first if name == "first" else second).measure()
            compare(name + "_records.jsonl", b"".join(map(trial.encode, rows)))
            count += 1
        else:
            totals, rows = (holdout if name in holdout.MODES else remedy).measure(name)
            for i, chunk in enumerate(holdout.parts(rows)):
                compare(f"{name}_{i:02}.jsonl", chunk)
                count += 1
        summary(name, totals)
        current = sum(len(row["changes"]) for row in rows)
        runs += current
        events += sum(2 * len(row["queries"]) * len(row["changes"]) for row in rows)
        del rows
        print(name, current, "tracks and all receipts match", flush=True)
    check((count, runs, events) == (16, 223312, 8982592), "replay totals")
    print("Replayed", events, "events including repeated cases across treatments", flush=True)

    result = independent.measure()
    summary("independent", result)
    check(result["paired"]["same_clean_and_separate_scopes"], "background control")
    print("Independent routing, prefix checks, paired cases and rotated controls passed", flush=True)


if __name__ == "__main__":
    tests()
    engineering()
    research()
    print("OK")
