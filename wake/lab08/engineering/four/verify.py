"""Read-only, offline reproduction. Run with Python 3.11 or newer."""

from pathlib import Path
import sys
import unittest
from zlib import crc32

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))


def ensure(test, detail):
    if not test:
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
             if p.name != manifest.name and not (p.is_dir() and p.name == "__pycache__")}
    ensure(found == wanted and len(found) == 76, "unexpected inventory")
    return wanted


def main():
    wanted = inspect()
    print("Inventory OK, including all records and code.", flush=True)
    import test_evidence
    import test_travel
    from account import accounts
    from audit_outcomes import audit
    from audit_travel import census, reread
    from contrast import cells
    from freeze import calibration
    from pairs import paired, examples
    from run_grid import build
    from second import compare, seal
    from strata import summary
    from sweep import build as third

    modules = (test_travel, test_evidence)
    tests = unittest.TestSuite(unittest.defaultTestLoader.loadTestsFromModule(m) for m in modules)
    check = unittest.TextTestRunner(verbosity=0).run(tests)
    ensure(check.wasSuccessful() and check.testsRun == 27 and not check.skipped, "unit checks")

    evidence = {n for n in wanted if n.endswith((".csv", ".json"))}
    original = {n: (ROOT / n).read_bytes().decode("utf-8") for n in evidence}
    consumed = set()

    def match(files):
        for name, text in files.items():
            ensure(name in original and name not in consumed, "unexpected output " + name)
            ensure(text == original[name], "replay mismatch " + name)
            consumed.add(name)

    match({"windows.csv": census(), "readers.csv": reread()})
    print("Travel OK, 69,696 inputs and two fresh readers.", flush=True)
    match({"frozen.json": calibration()[1], "mixed.json": seal()})
    first = build()
    first["dev_summary.csv"] = summary(first, "dev")
    first["dev_pairs.csv"] = paired(first, "dev")
    first["dev_examples.csv"] = examples(first)
    match(first)
    print("First grid OK, 8,640 cases.", flush=True)

    second = compare()
    for arm in ("ticks", "joint"):
        second[arm + "_summary.csv"] = summary(second, arm)
        second[arm + "_pairs.csv"] = paired(second, arm)
    second["contrast.csv"] = cells(second)
    match(second)
    print("Second grid OK, 3,168 paired rereads.", flush=True)

    final = third()
    final["sweep_summary.csv"] = summary(final, "sweep")
    final.update(accounts(final))
    match(final)
    print("Third grid OK, 10,800 cases and 3,600 triples.", flush=True)

    match({"checks.csv": audit(original)})
    ensure(consumed == evidence, "unexamined tables")
    ensure(inspect() == wanted, "inventory changed")
    print("Independent reconstruction OK, 25,776 runs and 1,674,288 prior decisions.")
    print("PASS, all 39 CSV and 6 JSON files reproduced byte for byte.")


if __name__ == "__main__":
    main()
