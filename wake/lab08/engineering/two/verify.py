"""Read-only reproduction. Run with Python 3.11 or later and no dependencies."""

from io import StringIO
from pathlib import Path
import sys
import unittest
from zlib import crc32


ROOT = Path(__file__).resolve().parent
PUBLIC = """
PLAN.md USAGE.md DEVELOPMENT.md HOLDOUT.md PIVOT.md IDEAS.md REPORT.md
renewal.py test_renewal.py audit_history.py histories.csv restart.csv
press.py train.py archive.csv attempts.csv rules.json test_press.py forecast.py
evaluate.py choices.csv products.csv identity.csv twins.csv audit_transfer.py
meter.py meter.csv pairs.csv audit_meter.py verify.py
""".split()


def require(ok, message):
    if not ok:
        raise ArithmeticError(message)


def inventory():
    lines = []
    for name in sorted(PUBLIC):
        path = ROOT / name
        require(path.is_file() and not path.is_symlink(), f"missing ordinary file {name}")
        data = path.read_bytes()
        lines.append(f"{crc32(data):08x} {len(data)} {name}\n")
    return "".join(lines).encode("ascii")


def check_files(outputs):
    for name, content in outputs.items():
        require((ROOT / name).read_bytes() == content.encode("utf-8"), f"rebuild differs: {name}")


def unit_checks(module, quantity):
    tests = unittest.defaultTestLoader.loadTestsFromModule(module)
    output = StringIO()
    result = unittest.TextTestRunner(stream=output, verbosity=1).run(tests)
    if not result.wasSuccessful() or result.testsRun != quantity or result.skipped:
        raise ArithmeticError(output.getvalue())


def engineering():
    import audit_history as audit
    import test_renewal

    unit_checks(test_renewal, 16)
    rows = audit.enumerate_histories()
    restart = audit.restart()
    check_files({"histories.csv": audit.render(rows), "restart.csv": audit.render(restart)})
    total = sum(row[1] for row in rows[1:])
    require((total, sum(r[-1] for r in rows[1:]), len(restart) - 1) == (559241, 10736, 6),
            "history or restart totals")
    print("OK renewal: 16 tests, 559241 suffix comparisons, 6 restart cases", flush=True)


def transfer():
    import audit_transfer
    import evaluate
    import press
    import test_press
    import train

    unit_checks(test_press, 8)
    archive = press.archive()
    rules, attempts = train.compile_archive(archive)
    before = {"archive.csv": archive, "attempts.csv": press.table(attempts),
              "rules.json": train.frozen(rules)}
    check_files(before)
    after = evaluate.score()
    check_files(after)
    require(audit_transfer.audit(before | after) == (1533, 18, 99840, 20903, 24),
            "rule certificate or twin counts")
    print("OK transfer: 8 tests, 1533 records, 18 certified rows, 99840 held-out jobs", flush=True)
    print("OK independent reverse tracking: 20903 endpoint and 24 continuity splits", flush=True)


def meters():
    import audit_meter
    import meter

    outputs = meter.examine()
    check_files(outputs)
    result = audit_meter.audit(outputs["meter.csv"], outputs["pairs.csv"])
    require(result == (16368, 171692, 22), "meter census or witnesses")
    for args, wanted in [(("0110", "xyxxy", 1), True), (("0110", "xyxxy", 0), False),
                         (("0011", "yy", 0), True)]:
        require(audit_meter.home_pair(*args) is wanted, "decoder example")
    for args in (("0110", "y", 0), ("0001", "y", 1), ("0101", "xyx", False)):
        try:
            audit_meter.home_pair(*args)
        except ValueError:
            continue
        raise ArithmeticError("decoder accepted invalid reading")
    print("OK two meter calculations: 16368 jobs, 171692 paths, 40 rows, 22 pairs", flush=True)


def main():
    sys.dont_write_bytecode = True
    sys.path.insert(0, str(ROOT))
    contents = ROOT / "CONTENTS.txt"
    require(not contents.is_symlink(), "unexpected inventory link")
    original = contents.read_bytes()
    require(inventory() == original, "inventory differs")
    engineering()
    transfer()
    meters()
    require(inventory() == original == contents.read_bytes(), "input changed")
    print("PASS: 10 CSV tables and the frozen rule file reproduced byte for byte")


if __name__ == "__main__":
    main()
