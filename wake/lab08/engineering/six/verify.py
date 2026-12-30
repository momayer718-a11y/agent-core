"""Read-only offline verification of every table. Python 3.11 or later."""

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
    ensure(found == wanted and len(found) == 110, "unexpected inventory")
    return wanted


def check_once(data):
    """Recount the report's no-prior-advance subset from recorded job traces."""
    import csv
    from collections import Counter
    from io import StringIO

    def rows(key):
        return csv.DictReader(StringIO(data["test_" + key + ".csv"]))

    cases = {(r["id"], r["arm"]): r for r in rows("cases") if r["old"] == "0"}
    traces = {r["trace"]: r["wait_queue_lag_AB"].split("/") for r in rows("traces")}
    runs = {(r["id"], r["arm"], r["rule"]): traces[r["trace"]] for r in rows("runs")
            if (r["id"], r["arm"]) in cases and r["rule"] in ("keep", "loose", "probe")}
    decisions = Counter()
    prices = Counter()
    for (i, arm), c in cases.items():
        t = int(c["event"]) + 1
        priority = int(c["first"])
        f = 3 * (1 - priority)
        before = runs[i, arm, "keep"]
        if arm == "0":
            pair = tuple(runs[i, a, "loose"][t][f] for a in ("0", "1"))
            decisions[(int(c["advance"]),) + pair] += 1
        for rule in ("loose", "probe"):
            after = runs[i, arm, rule]
            ensure(before[:t] == after[:t], "premature action")
            if rule == "loose":
                ensure(all(x[f] == after[t][f] for x in after[t:]), "late switch")
            if c["advance"] != "2":
                continue
            for actor, k in (("F", f), ("P", 3 * priority)):
                # Cost is the wait, the queue and one service tick.
                saved = sum(int(x[k]) + int(x[k + 1]) - int(y[k]) - int(y[k + 1])
                            for x, y in zip(before, after, strict=True))
                prices[rule, arm, actor, saved] += 1
    ensure(decisions == {(0, "1", "1"): 216, (2, "1", "0"): 112,
                         (2, "0", "0"): 56, (2, "1", "1"): 48}, "opportunity counts")
    expected = {("loose", "1", "F", 8): 168, ("loose", "1", "F", 0): 48,
                ("probe", "1", "F", 8): 216}
    for actor in ("F", "P"):
        expected["loose", "0", actor, -8] = 56
        expected["loose", "0", actor, 0] = 160
        expected["probe", "0", actor, -1] = 216
    for rule in ("loose", "probe"):
        expected[rule, "1", "P", 0] = 216
    ensure(prices == expected, "matched withdrawal costs")


def main():
    wanted = inspect()
    print("Inventory OK, 111 files including the inventory.", flush=True)
    import anonymous
    import audit_board
    import audit_earlygaps
    import audit_first
    import audit_second
    import first
    import matches
    import mechanism
    import reread
    import second
    import test_earlygaps
    import test_evidence
    import third

    suite = unittest.TestSuite(unittest.defaultTestLoader.loadTestsFromModule(m)
                               for m in (test_earlygaps, test_evidence))
    result = unittest.TextTestRunner(verbosity=0).run(suite)
    ensure(result.wasSuccessful() and result.testsRun == 30 and not result.skipped, "unit tests")
    expected = {n for n in wanted if n.endswith(".csv")}
    ensure(len(expected) == 66, "table count")
    original = {n: (ROOT / n).read_bytes().decode("utf-8") for n in expected}
    check_once(original)
    print("No previous early arrival, 216 ordinary and 216 early, matched costs OK.", flush=True)
    consumed = set()

    def match(files):
        for n, text in files.items():
            ensure(n in original and n not in consumed, "unexpected output " + n)
            ensure(text == original[n], "replay mismatch " + n)
            consumed.add(n)

    match({"gap_cases.csv": audit_earlygaps.census(),
           "streams.csv": audit_earlygaps.long_streams(),
           "readers.csv": audit_earlygaps.readers()})
    print("Gaps OK, 393,219 lists, 192,032 long-stream rows and two new readers.", flush=True)
    for held, p in [(False, "dev"), (True, "hold")]:
        match(first.build(held))
        match({p + "_audit.csv": audit_first.independent(original, held)})
        print(p, "OK, paired arrivals, returns and first decisions.", flush=True)
    for held, p in [(False, "short"), (True, "phase")]:
        match(second.build(held))
        match({p + "_matches.csv": matches.aliases(original, p)})
        match({p + "_audit.csv": audit_second.verify(original, held)})
        print(p, "OK, gap assignments, information classes and costs.", flush=True)
    for held, p in [(False, "board"), (True, "test")]:
        match(third.build(held))
        match({p + "_forecast.csv": mechanism.forecast(original, p),
               p + "_witnesses.csv": mechanism.witnesses(original, p)})
        match({p + "_audit.csv": audit_board.verify(original, held)})
        match(reread.examine(original, p))
        print(p, "OK, closures, opposite targets, matched edits and full burden.", flush=True)
    match({"blind.csv": anonymous.replay(original)})
    ensure(consumed == expected, "unexamined records")
    ensure(inspect() == wanted, "inventory changed")
    print("2,576 pairs, 61,344 runs, 3,522,816 jobs and 2,240,896 local decisions OK.")
    print("PASS, all 66 CSV files reproduced byte for byte.")


if __name__ == "__main__":
    main()
