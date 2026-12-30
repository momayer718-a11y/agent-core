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
    from audit_casebill import check
    from casebill import cost
    from linebook import produce
    from springs import rescore
    from audit_line import audit
    from mold import study
    from moldcheck import audit as check_mold
    from secondary import secondary
    from claims import confirm

    suite = unittest.defaultTestLoader.loadTestsFromNames([
        "test_casebill", "test_rail", "test_calendar", "test_mold", "test_evidence"])
    result = unittest.TextTestRunner(verbosity=1).run(suite)
    if not result.wasSuccessful() or result.skipped:
        raise ValueError("unit tests")
    print("Bills checked", check(cost), flush=True)
    frozen = {k: raw for k, raw in initial.items() if k.endswith(".csv")}
    unmatched = set(frozen)

    def match(group):
        for name, raw in group.items():
            if name not in unmatched or frozen[name] != raw:
                raise ValueError("table differs, unexpected or repeated: "+name)
            unmatched.remove(name)
        print("Rebuilt", len(group), "tables,", len(unmatched), "left", flush=True)

    for name in ("dev", "hold"):
        print("Front and queue", name, flush=True)
        match(produce(name == "hold", prefix=name))
        match(rescore(frozen, name == "hold"))
        print("Reconstruct from pin history and occupied ticks", name, flush=True)
        match(audit(frozen, name))
    for name in ("small", "wide", "steep"):
        print("Paired imprints", name, flush=True)
        match(study(name))
        match(check_mold(frozen, name))
        match(secondary(frozen, name))
    if unmatched:
        raise ValueError(("unverified tables", sorted(unmatched)))
    confirm(frozen)
    if inventory() != initial:
        raise ValueError("files changed")
    print("PASS.", result.testsRun, "tests,", len(frozen), "tables.",
          "All contact histories, timing contrasts and outcome counts reproduced.")


if __name__ == "__main__":
    run()
