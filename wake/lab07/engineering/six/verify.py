"""Rebuild and cross-check the frozen synthetic ledgers without writing files."""

import doctest
from hashlib import sha256
import os
from pathlib import Path
import re
import sys
import unittest


def require(ok, message):
    if not ok:
        raise AssertionError(message)


def snapshot():
    return {p.name: sha256(p.read_bytes()).digest() for p in Path(".").iterdir() if p.is_file()}


def verify():
    from audit import audit
    from bounds import fifth
    from first import first, pretty
    from held import fourth
    from isolation import isolate
    from limit_check import check_limits
    from reference import inspect
    from second import second
    import sightline
    from third import third

    before = snapshot()
    data = {k for k in before if k.endswith((".json", ".jsonl"))}
    checked = set()

    def compare(generated):
        for name, text in generated.items():
            require(name in data and name not in checked, "missing or duplicate ledger " + name)
            require(Path(name).read_bytes() == text.encode("utf-8"), "ledger mismatch " + name)
            checked.add(name)

    def stage(name, files):
        compare(files)
        print(name, len(files), "ledgers matched", flush=True)

    require("REPORT.md" in before, "missing report")
    for name in before:
        if name.endswith(".md"):
            for target in re.findall(r"\]\(([^)]+)\)", Path(name).read_text(encoding="utf-8")):
                require(target in before, "missing link in " + name + " to " + target)

    names = ["test_sightline", "test_world", "test_response", "test_limits"]
    suite = unittest.defaultTestLoader.loadTestsFromNames(names)
    results = unittest.TextTestRunner(verbosity=1).run(suite)
    require(results.wasSuccessful() and not results.skipped and results.testsRun == 32, "tests")
    examples = doctest.testmod(sightline)
    require(examples.failed == 0 and examples.attempted == 4, "projection examples")

    engineering = audit()
    compare({"audit.json": pretty(engineering)})
    print("Projection checks", engineering["small"]["cases"], "short lists,",
          engineering["validation"]["accepted"] + engineering["validation"]["rejected"],
          "numeric cases,", engineering["reverse_receipts"]["jobs"], "reverse receipts", flush=True)

    stage("Development", first())
    stage("Arrival and speed", second())
    stage("Position tests", third())
    dev = inspect(False)
    compare({"dev_reference.json": pretty(dev)})
    stage("Held schedules and controls", fourth())
    held = inspect(True)
    compare({"held_reference.json": pretty(held)})
    print("Independent decisions", dev["totals"]["local_decisions"],
          "+", held["totals"]["local_decisions"], flush=True)

    stage("Bound and paired contrasts", fifth())
    proof = check_limits()
    compare({"limit_check.json": pretty(proof)})
    print("Safe first releases", proof["reproduced"]["classes"]["max_safe_releases"],
          "matched counterexamples", proof["reproduced"]["primary"]["matched"], flush=True)
    replies = isolate()
    compare({"isolation.json": pretty(replies)})
    total = sum(replies["development"].values()) + sum(replies["held"].values())
    print("Distinct input and rule pairs", sum(replies["distinct_inputs_by_rule"].values()),
          "covering", total, "decisions", flush=True)
    require(checked == data and len(checked) == 31, "ledger coverage " + str(sorted(data-checked)))
    require(snapshot() == before, "directory files changed")
    print("OK", len(checked), "data files reproduced byte for byte, no changed files")


if __name__ == "__main__":
    sys.dont_write_bytecode = True
    root = Path(__file__).resolve().parent
    os.chdir(root)
    sys.path.insert(0, str(root))
    verify()
