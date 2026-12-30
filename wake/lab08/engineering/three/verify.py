"""Recreate the frozen study in memory using only this directory."""

import csv
from io import StringIO
from pathlib import Path
import sys
import unittest
from zlib import crc32


ROOT = Path(__file__).resolve().parent
FILES = """
PLAN.md
envelope.py test_envelope.py audit_envelope.py USAGE.md intervals.csv reopen.csv
FREEZE.md rig.py ledger.py trial.py watcher.py grade.py first_run.py test_timing.py catalog.csv rules.json
PIVOT.md pan.csv wheel.csv seals.csv scores.csv paired.csv
SEVEN.md relations.py second_run.py test_relations.py extended.json
CROSSOVER.md seven_scores.csv seven_pairs.csv seven_marks.csv seven_wheel.csv seven_pan.csv patterns.csv
EIGHT.md variety.py frontier.py third_run.py test_variety.py
IDEAS.md eight_scores.csv limits.csv eight_marks.csv eight_pan.csv eight_wheel.csv variety_patterns.csv
REPORT.md verify.py audit_scores.py audit_traces.py show_case.py
""".split()


def check(ok, reason):
    if not ok:
        raise ArithmeticError(reason)


def inventory():
    rows = []
    for name in sorted(FILES):
        path = ROOT / name
        check(path.is_file() and not path.is_symlink(), "missing regular file " + name)
        data = path.read_bytes()
        rows.append(f"{crc32(data):08x} {len(data)} {name}\n")
    return "".join(rows).encode("ascii")


def compare(outputs, rebuilt):
    for name, text in outputs.items():
        check(name not in rebuilt, "duplicate computation")
        check((ROOT / name).read_bytes() == text.encode("utf-8"), "rebuild differs: " + name)
        rebuilt.add(name)


def tests():
    import test_envelope
    import test_timing
    import test_relations
    import test_variety

    for module, expected in ((test_envelope, 16), (test_timing, 7),
                             (test_relations, 4), (test_variety, 6)):
        suite = unittest.defaultTestLoader.loadTestsFromModule(module)
        stream = StringIO()
        status = unittest.TextTestRunner(stream=stream, verbosity=1).run(suite)
        check(status.wasSuccessful() and status.testsRun == expected and not status.skipped,
              stream.getvalue())
    print("OK 16 engineering tests and 17 observer, timing and reader tests", flush=True)


def engineering(rebuilt):
    from audit_envelope import census, reopen

    table = census()
    reads = reopen()
    compare({"intervals.csv": table, "reopen.csv": reads}, rebuilt)
    for text, keys, want in ((table, ("histories", "readings", "pair_only"), (21297, 559341, 93692)),
                             (reads, ("inputs", "valid", "rejected"), (788, 3, 785))):
        rows = list(csv.DictReader(StringIO(text)))
        check(tuple(sum(int(row[k]) for row in rows) for k in keys) == want,
              "engine scope mismatch")
    print("OK 21297 histories, 559341 readings, 788 profiles read twice", flush=True)


def science(rebuilt):
    import first_run
    import rig
    import second_run
    import third_run
    import watcher

    raw = rig.archive()
    initial = watcher.serialize(watcher.freeze(raw, rig.CHANNELS))
    compare({"catalog.csv": raw, "rules.json": initial}, rebuilt)
    compare(first_run.rebuild(), rebuilt)
    print("OK six-step logs, paired controls and scores", flush=True)
    compare({"extended.json": watcher.serialize(second_run.develop())}, rebuilt)
    compare(second_run.rebuild(), rebuilt)
    print("OK seven-step forecasts under both encodings", flush=True)
    compare(third_run.rebuild(), rebuilt)
    print("OK eight-step traces, prices and information limits", flush=True)


def examples():
    from show_case import case

    for word in ("cabbabbb", "cabcabbb"):
        rows = list(case("pan", word, "a", -1))
        check(len(rows) == 32, "case length")
        chosen = {mode: (view, flags, old, result)
                  for mode, t, view, flags, _, old, result in rows if t == 5}
        real, meter, jammed = (chosen[k] for k in ("physical", "meter", "stuck"))
        check(real[2:] == ("3", "2") and meter[2:] == jammed[2:] == ("3", "3"),
              "example outcomes")
        if word == "cabbabbb":
            check(real[:2] == meter[:2] == ("1211032", list("1100")), "repetition case")
        else:
            check(real[:2] == jammed[:2] == ("1201221", list("1111"))
                  and meter[:2] == ("1301221", list("0000")), "variety case")


def main():
    sys.dont_write_bytecode = True
    sys.path.insert(0, str(ROOT))
    manifest = ROOT / "CONTENTS.txt"
    check(not manifest.is_symlink(), "unexpected inventory link")
    original = manifest.read_bytes()
    check(inventory() == original, "inventory differs")
    tests()
    rebuilt = set()
    engineering(rebuilt)
    science(rebuilt)
    check(rebuilt == {name for name in FILES if name.endswith((".csv", ".json"))},
          "unverified data file")
    from audit_scores import audit
    audit()
    examples()
    check(original == inventory() == manifest.read_bytes(), "files changed")
    print("PASS: 20 CSV and 2 JSON files reproduced byte for byte, 702 receipts checked")


if __name__ == "__main__":
    main()
