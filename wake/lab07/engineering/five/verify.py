"""Offline replay of a standalone copy of this directory. No writes."""

import doctest
import os
from pathlib import Path
import re
import sys
import unittest

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parent


def require(value, detail):
    if not value:
        raise AssertionError(detail)


def snapshot():
    return {p.name: p.read_bytes() for p in ROOT.iterdir() if p.is_file()}


def run_all():
    from audit import measure
    from example import witnesses
    from first import first
    from holdout import holdout
    from isolation import isolated
    from last import last
    from reference import reference
    from second import second
    from series import pretty
    import slots
    from third import third

    before = snapshot()
    for name, body in before.items():
        if name.endswith(".md"):
            for target in re.findall(r"\]\(([^)]+)\)", body.decode()):
                require(target in before, (name, target))
    suite = unittest.defaultTestLoader.loadTestsFromNames([
        "test_slots", "test_field", "test_contrast", "test_last", "test_evidence"
    ])
    result = unittest.TextTestRunner(verbosity=0).run(suite)
    require(result.wasSuccessful() and result.testsRun == 32 and not result.skipped, "unit tests")
    require(doctest.testmod(slots) == (0, 3), "slot examples")

    used = set()

    def compare(files):
        for name, content in files.items():
            require(name not in used, "duplicate output")
            require(before[name] == content.encode(), "different bytes in " + name)
            used.add(name)

    audit = measure()
    compare({"audit.json": pretty(audit)})
    print("Occupancy agrees on", audit["totals"]["cases"], "small cases and the large fixtures.",
          flush=True)

    for batch in (first, second, third, holdout, last):
        compare(batch())
        print(batch.__name__, "matches all recorded bytes.", flush=True)

    evidence = reference()
    compare({"reference.json": pretty(evidence)})
    summaries = [parts[w] for label, parts in evidence.items() if label != "substitution"
                 for w in ("press", "meter")]
    totals = [sum(item[k] for item in summaries) for k in ("scenes", "jobs", "rotation_pairs")]
    require(totals == [11104, 526080, 5728864], "incorrect coverage")
    print("Independent schedules, jobs, shift pairs", *totals, flush=True)
    fresh = isolated()
    compare({"isolation.json": pretty(fresh), "witnesses.json": pretty(witnesses())})
    require(sum(c["observations"] for c in fresh.values()) == 491520, "held local decisions")
    require(sum(c["distinct"] for c in fresh.values()) == 111944, "distinct inputs")
    print("Four isolated processes reproduce all 491520 held decisions.", flush=True)
    expected = {name for name in before if name.endswith((".json", ".jsonl"))}
    require(used == expected and len(used) == 28, "missing or unverified data")
    require(snapshot() == before, "directory content changed")
    print("PASS. All 28 evidence files reproduced with no changes.")


if __name__ == "__main__":
    os.chdir(ROOT)
    run_all()
