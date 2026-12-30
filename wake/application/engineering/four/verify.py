"""Rebuild the synthetic evidence offline. Only temporary directories are written."""

import argparse
import io
import json
import subprocess
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

import boundary
import crosscheck
import diagnostics
import laboratory
import marks
import relay
import relay_check
import setup_field
import test_narrowing

ROOT = Path(__file__).resolve().parent
TEST = unittest.TestCase()
COMPACT = {"FIELD", "TIMES", "RELAY", "ARRIVAL"}


def check(name, value):
    opts = {"separators": (",", ":")} if name in COMPACT else {"indent": 2}
    raw = (json.dumps(value, sort_keys=True, **opts) + "\n").encode()
    if raw != (ROOT / (name + ".json")).read_bytes():
        raise ValueError("mismatch in " + name)


def read(name):
    data = json.loads((ROOT / (name + ".json")).read_bytes())
    check(name, data)
    return data


def module_tests():
    log = io.StringIO()
    suite = unittest.defaultTestLoader.loadTestsFromModule(test_narrowing)
    result = unittest.TextTestRunner(stream=log).run(suite)
    if result.testsRun != 12 or not result.wasSuccessful() or result.skipped:
        raise RuntimeError(log.getvalue())
    with TemporaryDirectory() as stage:
        folder = Path(stage)
        package = folder / "corework"
        package.mkdir()
        (package / "__init__.py").touch()
        (package / "narrowing.py").write_bytes((ROOT / "narrowing.py").read_bytes())
        tests = (ROOT / "test_narrowing.py").read_bytes()
        source = b"from narrowing import history"
        TEST.assertEqual(tests.count(source), 1)
        (folder / "test_narrowing.py").write_bytes(
            tests.replace(source, b"from corework.narrowing import history"))
        cmd = [sys.executable, "-B", "-O", "-S", "-E", "-W", "error",
               "-m", "unittest", "-q", "test_narrowing"]
        proc = subprocess.run(cmd, cwd=folder, capture_output=True, timeout=120)
        TEST.assertEqual(proc.returncode, 0, proc.stderr)
        TEST.assertIn(b"Ran 12 tests", proc.stderr)
        TEST.assertEqual((ROOT / "narrowing.py").read_bytes(), (package / "narrowing.py").read_bytes())
    print("PASS module and unchanged package copy: 12 tests each, 37448 short histories",
          flush=True)


def archives():
    crosscheck.boundary(read("BOUNDARY"))
    old, current = read("FROZEN"), read("LOCKED")
    dev, first = read("FIELD"), read("TIMES")
    pairs = crosscheck.check_development(old, dev, first, read("SCORES"))
    check("PAIRS", pairs)
    print("PASS development reconstruction and equal-input pairs", flush=True)
    new, second = read("RELAY"), read("ARRIVAL")
    crossed = relay_check.check(current, new, second, read("TOTALS"), read("DEPTHS"))
    check("CROSSED", crossed)
    check("DIAGNOSTICS", diagnostics.summarize(dev, first, new, second, crossed))
    print("PASS independent stock and interval reconstruction: 36 crossed pairs, diagnostics",
          flush=True)
    return old, current


def progress(total):
    def show(n):
        if n % (total // 4) == 0:
            print("Measured", n, "of", total, flush=True)
    return show


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--records-only", action="store_true",
                        help="check archived records without new process measurements")
    args = parser.parse_args()
    if args.records_only:
        archives()
        print("Records only. No module tests or physical rerun.")
        return
    module_tests()
    dev_policy, fresh_policy = archives()
    check("BOUNDARY", boundary.run())
    print("PASS 10 process handoffs and two pipe backpressure tests", flush=True)
    check("FROZEN", setup_field.freeze())
    check("LOCKED", relay.freeze())
    print("PASS 16 ordinary deliveries and two old tables", flush=True)
    dev = laboratory.measure(dev_policy, setup_field.worlds(), progress=progress(384))
    check("FIELD", dev)
    times, scores = marks.score(dev, dev_policy, setup_field.project)
    check("TIMES", times)
    check("SCORES", scores)
    print("PASS development: 384 runs plus 1152 intervention copies", flush=True)
    fresh = relay.run(fresh_policy, progress(1008))
    for name, key in (("RELAY", "ledger"), ("ARRIVAL", "times"),
                      ("TOTALS", "totals"), ("DEPTHS", "depths")):
        check(name, fresh[key])
    print("PASS relay series: 1008 runs plus 3024 intervention copies", flush=True)
    print("PASS all 13 JSON files reproduced byte for byte", flush=True)


if __name__ == "__main__":
    main()
