"""Offline, read-only replay using only this directory and the standard library."""

import json
import unittest

import audit
import check_fork
import csvfix
import holdaudit
import reach
import reachcheck
import test_firstfork
import transfer


def compare(files, names):
    holdaudit.require(set(files) == set(names.split()), "unexpected regenerated files")
    for name, text in files.items():
        holdaudit.require((holdaudit.HERE/name).read_bytes() == text.encode("utf-8"), name)


def main():
    suite = unittest.defaultTestLoader.loadTestsFromModule(test_firstfork)
    result = unittest.TextTestRunner().run(suite)
    holdaudit.require(result.wasSuccessful() and result.testsRun == 15 and not result.skipped,
                      "contract tests")
    counts = check_fork.check()
    compare({"checks.json": json.dumps(counts, sort_keys=True, indent=2)+"\n"}, "checks.json")
    print("Exhaustive counts", counts, flush=True)

    # Reconstruct from the published inputs, then use separate physical oracles.
    compare(csvfix.develop(), "dev.csv dev_totals.csv example.json")
    compare(transfer.held(), "held13.csv held19.csv totals.csv twins.json")
    compare(reach.study(), "classes.csv limits.json")
    print("All regenerated data agree byte for byte.", flush=True)
    for development in (True, False):
        print("Independent ledger rows", holdaudit.verify_ledgers(development), flush=True)
    holdaudit.twin_checks()
    reachcheck.verify()
    audit.check()
    print("PASS")


if __name__ == "__main__":
    main()
