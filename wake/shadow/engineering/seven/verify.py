"""Read-only replay of all three studies. No external dependencies or data."""

import json
import unittest

import audit
import check_sets
import ledgercheck
import record
import rotation
import test_splitsets
import trial
import turncheck


def compare(files, names):
    expected = names.split()
    ledgercheck.ensure(sorted(files) == sorted(expected), "unexpected output set")
    for name in expected:
        data = (ledgercheck.HERE/name).read_bytes()
        ledgercheck.ensure(data == files[name].encode("utf-8"), ("replay", name))
    print("Byte-for-byte replay", *expected, flush=True)


def main():
    tests = unittest.defaultTestLoader.loadTestsFromModule(test_splitsets)
    status = unittest.TextTestRunner().run(tests)
    ledgercheck.ensure(status.wasSuccessful() and status.testsRun == 15 and not status.skipped,
                       "contract tests")
    counts = check_sets.check()
    compare({"checks.json": json.dumps(counts, indent=2, sort_keys=True)+"\n"}, "checks.json")
    print("Column families", counts, flush=True)

    compare(record.development(), "dev.csv dev_totals.json")
    ledgercheck.check_dev()
    compare(trial.held(), "held.csv outside.csv totals.json evidence.json")
    ledgercheck.check_held()
    compare(rotation.study(), "turns.csv rotated.json witnesses.json")
    turncheck.verify()
    audit.check()
    print("PASS")


if __name__ == "__main__":
    main()
