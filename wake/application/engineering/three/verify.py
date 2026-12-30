"""Read-only offline rebuild. All process experiments use disposable directories."""

import argparse
import io
import json
import subprocess
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

import chronology
import field
import move_policy
import move_reference
import move_trial
import reference
import test_decisionlog

ROOT = Path(__file__).resolve().parent
TEST = unittest.TestCase()


def compare(name, value):
    options = {"separators": (",", ":")} if name in ("TRIALS", "MOVES") else {"indent": 2}
    actual = (json.dumps(value, sort_keys=True, **options) + "\n").encode()
    if actual != (ROOT / (name + ".json")).read_bytes():
        raise ValueError("record mismatch: " + name)


def load(name):
    value = json.loads((ROOT / (name + ".json")).read_bytes())
    compare(name, value)
    return value


def tests():
    suite = unittest.defaultTestLoader.loadTestsFromModule(test_decisionlog)
    log = io.StringIO()
    result = unittest.TextTestRunner(stream=log).run(suite)
    if not result.wasSuccessful() or result.testsRun != 12 or result.skipped:
        raise RuntimeError(log.getvalue())
    # Rehearse the single-file handoff. Change only the test import.
    with TemporaryDirectory() as base:
        package = Path(base) / "corework"
        package.mkdir()
        (package / "__init__.py").touch()
        source = (ROOT / "decisionlog.py").read_bytes()
        (package / "decisionlog.py").write_bytes(source)
        body = (ROOT / "test_decisionlog.py").read_bytes()
        before = b"from decisionlog import replay"
        TEST.assertEqual(body.count(before), 1)
        (Path(base) / "test_decisionlog.py").write_bytes(
            body.replace(before, b"from corework.decisionlog import replay"))
        proc = subprocess.run([sys.executable, "-B", "-O", "-S", "-E", "-W", "error",
                               "-m", "unittest", "-q", "test_decisionlog"],
                              cwd=base, capture_output=True, timeout=180)
        TEST.assertEqual(proc.returncode, 0, proc.stderr)
        TEST.assertIn(b"Ran 12 tests", proc.stderr)
        TEST.assertEqual((package / "decisionlog.py").read_bytes(), source)
    print("PASS replay and package import under optimization: 12 tests each, 37449 words",
          flush=True)


def check_order_record(data):
    # Check even the projections that do not enter the field scores.
    reference.chronology(data)
    expected = [
        {"op": "predict", "id": "job", "query": "A", "input": "a"*64,
         "version": "b"*64, "proposal": "ready", "hold": True, "tick": 7},
        {"op": "observe", "id": "job", "outcome": "busy", "tick": 7},
    ]
    TEST.assertEqual(data["common_events"], expected)
    TEST.assertEqual([r["order"] for r in data["schedules"]],
                     ["QRSPO", "QSPRO", "QSRPO", "SQPRO", "SQRPO"])
    TEST.assertTrue(all(r["hold"] is True for r in data["schedules"]))
    cuts = [(r["interrupted"], r["cut"]) for r in data["interruptions"]["guarded"]]
    TEST.assertEqual(cuts, [(p, c) for p in "SP" for c in ("before", "after")])
    for row in (data["interruptions"]["plain"], data["last_write"], data["side_channel"]):
        TEST.assertIs(row["hold"], True)
        TEST.assertEqual(row["effective_scope"], "after")
        TEST.assertIs(row["prediction_before_result"], False)


def archives():
    chronology_data = load("CHRONOLOGY")
    check_order_record(chronology_data)
    a = load("FROZEN")
    limits = reference.check_field(a, load("TRIALS"), load("SCORES"))
    compare("CEILINGS", limits)
    b = load("MOVE_FROZEN")
    moves = move_reference.check_moves(b, load("MOVES"), load("MOVE_SCORES"), load("TWINS"))
    compare("LIMITS", moves)
    print("PASS independent reconstructions: timing, returns, scopes, scores, ceilings, twins",
          flush=True)
    return a, b


def progress(total):
    def show(count):
        if count % (total // 4) == 0:
            print("Measured", count, "of", total, flush=True)
    return show


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--records-only", action="store_true",
                        help="check archived data without rerunning physical experiments")
    args = parser.parse_args()
    if args.records_only:
        archives()
        print("Records only. Physical experiments and module tests skipped.")
        return
    tests()
    a, b = archives()
    compare("CHRONOLOGY", chronology.run())
    print("PASS five orders, interrupted writes, retries, races and side channel", flush=True)
    compare("FROZEN", field.calibration())
    compare("MOVE_FROZEN", move_policy.calibration())
    print("PASS 42 old jobs and both frozen tables", flush=True)
    main_series = field.run(a["policy"], progress(3456))
    compare("TRIALS", main_series["runs"])
    compare("SCORES", main_series["scores"])
    print("PASS 3456 runs, 13824 attempts, six judgments per request", flush=True)
    secondary = move_trial.run(b, progress(864))
    compare("MOVES", secondary["runs"])
    compare("MOVE_SCORES", secondary["scores"])
    compare("TWINS", secondary["twins"])
    print("PASS 864 runs, 2592 attempts, four views, six rules and 12 extra twin pairs",
          flush=True)
    print("PASS all 10 data files reproduced byte for byte", flush=True)


if __name__ == "__main__":
    main()
