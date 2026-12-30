"""Offline full replay. Run with Python 3.11+ and -B in the standalone directory."""

import hashlib
from pathlib import Path
import re
import sys
import unittest


ROOT = Path(__file__).resolve().parent
LIST = "SHA256SUMS.txt"
sys.dont_write_bytecode = True


def inventory():
    if (ROOT / LIST).is_symlink() or not (ROOT / LIST).is_file():
        raise ValueError("missing manifest")
    physical = {}
    for path in sorted(ROOT.iterdir()):
        if path.is_symlink() or not path.is_file() or not re.fullmatch(
                r"[A-Za-z0-9_]+\.(?:txt|md|py|csv)", path.name):
            raise ValueError("unexpected entry")
        if path.name != LIST:
            physical[path.name] = path.read_bytes()
    expected = "".join(hashlib.sha256(data).hexdigest()+"  "+key+"\n"
                       for key, data in physical.items())
    if expected.encode("ascii") != (ROOT / LIST).read_bytes():
        raise ValueError("manifest mismatch")
    return physical


def run():
    initial = inventory()
    print("Matched manifest for", len(initial), "files", flush=True)
    from audit_lagparts import check
    from lagparts import parts
    from panels import develop
    from held import rescore, holdout, reserved, development
    from bounds import limits
    from reconcile import reconcile
    from wear import study
    from wear_check import check as crosscheck
    from claims import confirm

    suite = unittest.defaultTestLoader.loadTestsFromNames(
        ["test_lagparts", "test_press", "test_evidence"])
    result = unittest.TextTestRunner(verbosity=1).run(suite)
    if not result.wasSuccessful() or result.skipped:
        raise ValueError("unit tests")
    print("Valid, rejected, paired rows:", check(parts), flush=True)
    frozen = {k: raw for k, raw in initial.items() if k.endswith(".csv")}
    unmatched = set(frozen)

    def match(group):
        for name, raw in group.items():
            if name not in unmatched or frozen[name] != raw:
                raise ValueError("table differs, unexpected or repeated: "+name)
            unmatched.remove(name)
        print("Rebuilt", len(group), "tables,", len(unmatched), "left", flush=True)

    for key, grid in (("dev", development), ("hold", reserved)):
        print(key, "policy replay", flush=True)
        if key == "dev":
            match(develop())
            match(rescore(frozen))
        else:
            match(holdout())
        match(limits(key, grid))
        print(key, "independent event and outcome reconstruction", flush=True)
        match(reconcile(frozen, key))
    for delay in (0, 15):
        print("Changed lifetimes, receipt lag", delay, flush=True)
        match(study(delay))
        match(crosscheck(frozen, delay))
    if unmatched:
        raise ValueError(("unverified tables", sorted(unmatched)))
    confirm(frozen)
    if inventory() != initial:
        raise ValueError("files changed")
    print("PASS.", result.testsRun, "tests,", len(frozen), "tables.",
          "All local choices, comparisons and census bounds reproduced.")


if __name__ == "__main__":
    run()
