"""Read-only offline replay of all six cohorts. Python 3.11 or later."""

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
    ensure(found == wanted and len(found) == 83, "unexpected inventory")
    return wanted


def main():
    wanted = inspect()
    print("Inventory OK, 84 files including the inventory.", flush=True)
    import audit_cadence
    import audit_localpast
    import audit_site
    import audit_transition
    import cadence
    import cyclescore
    import hidden
    import measure
    import replay_actions
    import test_evidence
    import test_localpast
    import transition
    import views

    modules = (test_localpast, test_evidence)
    tests = unittest.TestSuite(unittest.defaultTestLoader.loadTestsFromModule(m) for m in modules)
    check = unittest.TextTestRunner(verbosity=0).run(tests)
    ensure(check.wasSuccessful() and check.testsRun == 29 and not check.skipped, "unit tests")

    expected = {n for n in wanted if n.endswith(".csv")}
    ensure(len(expected) == 49, "table count")
    original = {n: (ROOT / n).read_bytes().decode("utf-8") for n in expected}
    consumed = set()

    def match(files):
        for name, text in files.items():
            ensure(name in original and name not in consumed, "unexpected output " + name)
            ensure(text == original[name], "replay mismatch " + name)
            consumed.add(name)

    match({"prefixes.csv": audit_localpast.census(), "reread.csv": audit_localpast.reopen()})
    print("Prefixes OK, 117,649 inputs and two fresh readers.", flush=True)
    for held, p in [(False, "dev"), (True, "hold")]:
        match(measure.build(held))
        match({p + "_check.csv": audit_site.independent(original, held),
               p + "_views.csv": views.visible(original, p)})
        print(p, "OK, schedules, service, first edits and local prefixes.", flush=True)

    for held, p in [(False, "short"), (True, "long")]:
        match(transition.build(held))
        match({p + "_pairs.csv": audit_transition.verify_transition(original, held)})
        print(p, "OK, all switch points, costs and complete word counts.", flush=True)

    for held, p in [(False, "cycle"), (True, "check")]:
        match(cadence.build(held))
        match({p + "_audit.csv": audit_cadence.audit(original, held)})
        print(p, "OK, matching histories, event order and complete clearance.", flush=True)

    match(cyclescore.score(original))
    match({"hidden.csv": hidden.compare_sixth(original)})
    print("8,880 predictions and 480 sixth-position pairs OK.", flush=True)
    match({"blind.csv": replay_actions.blind(original)})
    ensure(consumed == expected, "unexamined records")
    ensure(inspect() == wanted, "inventory changed")
    print("60,828 runs, 3,096,648 jobs and 1,516,800 anonymized decisions OK.")
    print("PASS, all 49 CSV files reproduced byte for byte.")


if __name__ == "__main__":
    main()
