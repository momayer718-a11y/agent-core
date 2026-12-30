"""Run from a copy of this directory with python3 -B verify.py. No writes."""

import sys

sys.dont_write_bytecode = True

from hashlib import sha256
import os
from pathlib import Path
import unittest


def snapshot():
    result = {}
    for p in Path.cwd().iterdir():
        if p.is_symlink():
            raise ValueError("unexpected symlink")
        if p.name == "__pycache__" and p.is_dir():
            continue
        if not p.is_file():
            raise ValueError("unexpected subdirectory")
        stat = p.stat()
        result[p.name] = (sha256(p.read_bytes()).hexdigest(), stat.st_size,
                          stat.st_mtime_ns, stat.st_mode)
    return result


def inventory():
    before = snapshot()
    manifest = "SHA256SUMS.txt"
    entries = [line.split("  ", 1) for line in Path(manifest).read_text().splitlines()]
    wanted = {name: digest for digest, name in entries}
    if len(wanted) != len(entries) or set(wanted) != set(before) - {manifest}:
        raise ValueError("missing, extra or duplicate files")
    for name, expected in wanted.items():
        if expected != before[name][0]:
            raise ValueError("content mismatch in " + name)
    return before


def check_example():
    from signals import suggest

    actual = suggest([
        {"run": "r1", "reads": ["paper", "ink"], "changed": ["print"]},
        {"run": "r2", "reads": ["paper"], "changed": []},
    ])
    names = "resource item support read_only change_only neither twins rise fall flat mixed".split()
    values = [[r[k] for k in names] for r in actual]
    if values != [["ink", "print", 1, 0, 0, 1, 0, 1, 0, 0, 0],
                  ["paper", "print", 1, 1, 0, 0, 0, 0, 0, 0, 0]]:
        raise ValueError("example mismatch")


def main():
    os.chdir(Path(__file__).resolve().parent)
    before = inventory()
    print("inventory", len(before), "files", flush=True)

    import audit_signals
    import feeder
    import independent
    import signals
    import summaries
    import test_signals

    suite = unittest.defaultTestLoader.loadTestsFromModule(test_signals)
    outcome = unittest.TextTestRunner().run(suite)
    if not outcome.wasSuccessful() or outcome.testsRun != 12 or outcome.skipped:
        raise ValueError("unit tests incomplete")
    check_example()
    audit_signals.check(signals.suggest)
    files = feeder.build()
    print("recreated all 2500 schedules and 75000 worlds", flush=True)
    files.update(summaries.build(files))
    if set(files) != {n for n in before if n.endswith(".csv")} or len(files) != 8:
        raise ValueError("incomplete tables")
    for name, content in files.items():
        if content != Path(name).read_bytes():
            raise ValueError("regeneration mismatch in " + name)
    print("8 tables are byte-identical", flush=True)
    independent.check()
    if before != snapshot():
        raise ValueError("directory changed")
    print("PASS | signals, contrasts, replay sets, schedules, pairing | files unchanged")


if __name__ == "__main__":
    main()
