"""Offline verification of the seventh release. Uses only nearby records."""

import csv
from collections import Counter
from io import StringIO
from pathlib import Path
import sys
import unittest
from zlib import crc32

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))


def ensure(ok, detail):
    if not ok:
        raise RuntimeError(detail)


def inspect():
    manifest = ROOT / "CONTENTS.txt"
    ensure(manifest.is_file() and not manifest.is_symlink(), "missing inventory")
    wanted = set()
    for row in manifest.read_text(encoding="utf-8").splitlines():
        name, size, check = row.split()
        p = ROOT / name
        ensure(name == p.name and name not in wanted and name != manifest.name, name)
        ensure(p.is_file() and not p.is_symlink(), "missing file " + name)
        raw = p.read_bytes()
        ensure(len(raw) == int(size) and f"{crc32(raw):08x}" == check, "changed file " + name)
        wanted.add(name)
    found = {p.name for p in ROOT.iterdir()
             if p.name != manifest.name and not (p.is_dir() and not p.is_symlink()
                                                  and p.name == "__pycache__")}
    ensure(found == wanted and len(found) == 111, "unexpected inventory")
    return wanted


def entries(raw, name):
    return csv.DictReader(StringIO(raw[name + ".csv"]))


def check_repair(raw):
    """Recount the held recurrence filter directly from the original paths."""
    def rows(key):
        return entries(raw, "repeat_" + key)

    trips = {r["plan"]: [v.split(".")[4:] for v in r["starts_ready_meters"].split("/")]
             for r in rows("journeys")}
    lines = {r["tape"]: r["wait_press_collection"].split("/") for r in rows("traces")}
    runs = {(r["id"], r["rule"]): lines[r["tape"]] for r in rows("runs")}
    tally = Counter()
    for r in rows("cases"):
        i, x, step = r["id"], trips[r["plan"]], len(r["tempo"])
        q, target = runs[i, "quiet"], runs[i, "oracle"]
        errors = [j for j in range(12, len(x)) if q[j][0] < target[j][0]]
        if not errors:
            continue
        k = errors[0]
        tally["first"] += 1
        again = [j for j in errors[1:] if not (j - k) % step
                 and x[k - 4:k + 1] == x[j - 4:j + 1]]
        tally["positions"] += len(again)
        if again:
            tally["days"] += 1
            for mode in ("once", "brake", "echo", "older"):
                if any(runs[i, mode][j][0] == "1" for j in again):
                    tally[mode] += 1
    ensure(tally == dict(first=808, positions=2388, days=548, once=548, echo=548, brake=548,
                         older=232), "repeated settings and repairs")


def count(raw):
    def sums(items, keys):
        xs = list(items)
        return tuple(sum(int(r[k]) for r in xs) for k in keys.split())

    audits = [r for batch in ("pilot", "turn", "ride", "cross", "loop", "repeat")
              for r in entries(raw, batch + "_audit")]
    a = sums(audits, "schedules runs services local_actions immediate_after_initial")
    b = sums(entries(raw, "blind"), "runs decisions distinct waits")
    ensure(len(audits) == 6 and a == (11424, 106752, 7644672, 3418272, 897664), "audit totals")
    ensure(b == (a[1] - a[0], a[3], 371006, 2047904), "anonymous totals")
    print(f"{a[0]:,} schedules, {a[1]:,} runs, {a[2]:,} jobs and {a[3]:,} local choices OK.")


def main():
    wanted = inspect()
    print("Inventory OK, 112 files including the inventory.", flush=True)
    import aliases
    import anonymous
    import audit_cart
    import audit_loop
    import audit_span
    import audit_transfer
    import cart
    import loop
    import replace
    import test_evidence
    import test_habitspan
    import transfer

    suite = unittest.TestSuite(unittest.defaultTestLoader.loadTestsFromModule(m)
                               for m in (test_habitspan, test_evidence))
    result = unittest.TextTestRunner(verbosity=0).run(suite)
    ensure(result.wasSuccessful() and result.testsRun == 30 and not result.skipped, "unit tests")
    expected = {n for n in wanted if n.endswith(".csv")}
    ensure(len(expected) == 65, "table count")
    raw = {n: (ROOT / n).read_bytes().decode("utf-8") for n in expected}
    consumed = set()

    def match(files):
        for n, text in files.items():
            ensure(n in raw and n not in consumed, "unexpected output " + n)
            ensure(text == raw[n], "replay mismatch " + n)
            consumed.add(n)

    match({"words.csv": audit_span.census(), "fresh.csv": audit_span.fresh()})
    print("Habit spans OK, 88,573 words plus three long inputs and two fresh readers.", flush=True)
    for held, tag in enumerate(("pilot", "turn")):
        match(transfer.generate(bool(held)))
        match({tag + "_audit.csv": audit_transfer.review(raw, bool(held))})
        print(tag, "OK, travel, queues, histories and single changes.", flush=True)
    for held, tag in enumerate(("ride", "cross")):
        match(cart.generate(bool(held)))
        match({tag + "_aliases.csv": aliases.conflicts(raw, tag)})
        match({tag + "_audit.csv": audit_cart.review(raw, bool(held))})
        print(tag, "OK, returning carts, incompatible histories and charges.", flush=True)
    for held, tag in enumerate(("loop", "repeat")):
        match(loop.generate(bool(held)))
        match(replace.examine(raw, tag))
        match({tag + "_audit.csv": audit_loop.review(raw, bool(held))})
        print(tag, "OK, mistakes, recurrence and replacement.", flush=True)
    check_repair(raw)
    match({"blind.csv": anonymous.replay(raw)})
    ensure(consumed == expected, "unexamined tables")
    count(raw)
    ensure(inspect() == wanted, "inventory changed")
    print("PASS, all 65 CSV files reproduced byte for byte.")


if __name__ == "__main__":
    main()
