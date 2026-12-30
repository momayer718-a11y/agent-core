"""Offline read-only replay. Run with python3.14 -B verify.py."""

import doctest
from hashlib import sha256
import os
from pathlib import Path
import re
import sys
import unittest


def require(ok, why):
    if not ok:
        raise AssertionError(why)


def snapshot():
    return {p.name: sha256(p.read_bytes()).digest() for p in Path(".").iterdir() if p.is_file()}


def verify():
    from audit import audit
    from expense_check import inspect
    from explain import fifth
    from first import first, pretty
    from held import fourth
    import localcue
    from review import replay
    from second import second
    from third import third
    from witness_check import inspect_witnesses

    before = snapshot()
    files = {p for p in before if p.endswith((".json", ".jsonl"))}
    visited = set()

    def compare(batch):
        for name, text in batch.items():
            require(name in files and name not in visited, "missing or duplicate data " + name)
            require(text.encode("utf-8") == Path(name).read_bytes(), "ledger mismatch " + name)
            visited.add(name)

    require("REPORT.md" in before, "missing report")
    for name in before:
        if name.endswith(".md"):
            for item in re.findall(r"\]\(([^)]+)\)", Path(name).read_text(encoding="utf-8")):
                require(item in before, "unresolved reference from " + name + " to " + item)
    suite = unittest.defaultTestLoader.loadTestsFromNames(
        ["test_localcue", "test_rig", "test_channels", "test_peak", "test_witnesses", "test_review"])
    tests = unittest.TextTestRunner().run(suite)
    require(tests.wasSuccessful() and tests.testsRun == 40 and not tests.skipped, "unit tests")
    examples = doctest.testmod(localcue)
    require(examples.attempted == 4 and not examples.failed, "examples")

    engineering = audit()
    compare({"audit.json": pretty(engineering)})
    print("Local projection", engineering["legal"]["all"]["lists"], "small schedules and",
          engineering["reverse"]["columns"], "columns in reverse time order", flush=True)

    for generate in (first, second, third):
        compare(generate())
    dev = inspect()
    compare({"dev_check.json": pretty(dev)})
    print("Development replay", dev["coverage"], flush=True)

    print("Rebuilding nine held policies and five memory interventions", flush=True)
    compare(fourth())
    print("Held ledgers matched. Checking receipts, actions, and payments independently", flush=True)
    held = inspect(True)
    compare({"held_check.json": pretty(held)})
    print("Held replay", held["coverage"], flush=True)

    compare(fifth())
    proofs = inspect_witnesses()
    compare({"witness_check.json": pretty(proofs)})
    print("Earlier receipts and incompatible histories", proofs, flush=True)

    local = replay()
    compare({"local_replay.json": pretty(local)})
    print("Peak decisions from only local inputs", sum(x["decisions"] for x in local.values()),
          flush=True)
    require(visited == files and len(visited) == 36, "data coverage " + str(sorted(files-visited)))
    require(snapshot() == before, "directory files changed")
    print("OK", len(visited), "data files reproduced byte for byte, no changed files")


if __name__ == "__main__":
    sys.dont_write_bytecode = True
    root = Path(__file__).resolve().parent
    os.chdir(root)
    sys.path.insert(0, str(root))
    verify()
