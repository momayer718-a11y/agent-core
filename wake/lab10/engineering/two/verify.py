"""Read-only verification. Copy this directory and run python3.14 -B verify.py."""

import sys

sys.dont_write_bytecode = True

from hashlib import sha256
import os
from pathlib import Path
import unittest


def state():
    items = {}
    for p in Path.cwd().iterdir():
        if p.is_symlink():
            raise ValueError("unexpected symlink")
        if p.is_dir() and p.name == "__pycache__":
            continue
        if not p.is_file():
            raise ValueError("unexpected non-file")
        st = p.stat()
        items[p.name] = (sha256(p.read_bytes()).hexdigest(), st.st_size, st.st_mtime_ns, st.st_mode)
    return items


def inventory():
    initial = state()
    manifest = "SHA256SUMS.txt"
    entries = [line.split("  ", 1) for line in Path(manifest).read_text().splitlines()]
    listed = {name: digest for digest, name in entries}
    if set(listed) != set(initial) - {manifest} or len(listed) != len(entries):
        raise ValueError("missing, extra or duplicate file")
    for name, digest in listed.items():
        if initial[name][0] != digest:
            raise ValueError("content mismatch in " + name)
    return initial


def interfaces():
    import audit_delay
    import delay
    import test_delay

    suite = unittest.defaultTestLoader.loadTestsFromModule(test_delay)
    outcome = unittest.TextTestRunner().run(suite)
    if not outcome.wasSuccessful() or outcome.testsRun != 12 or outcome.skipped:
        raise ValueError("incomplete interface tests")
    audit_delay.check(delay.routes)
    trace = [{"active": ["A"], "output": False}, {"active": [], "output": False},
             {"active": ["B"], "output": True}, {"active": ["A"], "output": False}]
    if delay.routes(trace, 3) != [{"resource": "A", "lag": 2}, {"resource": "B", "lag": 0}]:
        raise ValueError("example failed")


def rebuild(initial):
    import extra
    import freeze
    import grading
    import tables
    import trial

    verified = set()

    def compare(files):
        for name, data in files.items():
            if name in verified or Path(name).read_bytes() != data:
                raise ValueError("regeneration mismatch in " + name)
            verified.add(name)

    development = tables.build()
    compare(development)
    fitted = freeze.build(development["development.csv"])
    compare(fitted)
    print("development, matched training and frozen rules reproduced", flush=True)

    rules = fitted["rules.json"]
    original = trial.build(rules)
    compare({"predictions.csv": original})
    compare(grading.build(original))
    print("fresh predictor, held-out words, disclosures and grades reproduced", flush=True)

    last = tables.dump(extra.proposals(rules))
    compare({"last_predictions.csv": last})
    compare(extra.reveal(last))
    if verified != {f for f in initial if f.endswith((".csv", ".json"))} or len(verified) != 15:
        raise ValueError("incomplete data coverage")
    print("15 data files byte-identical", flush=True)


def independent():
    import check_extra
    import check_grades
    import check_line
    import check_models

    check_line.development()
    check_line.shifts()
    models = check_models.learn()
    check_models.forecasts(models)
    check_grades.check()
    check_extra.check()


def main():
    os.chdir(Path(__file__).resolve().parent)
    before = inventory()
    print("inventory", len(before), "files", flush=True)
    interfaces()
    rebuild(before)
    independent()
    if state() != before:
        raise ValueError("input directory changed")
    print("PASS | fixed routes, queues, blinded forecasts, timing uncertainty | files unchanged")


if __name__ == "__main__":
    main()
