"""Run local checks on the complete study directory without writing files."""

import os
from pathlib import Path
import re
import sys
import unittest
from zlib import crc32


def inventory() -> dict[str, bytes]:
    saved = {}
    with Path("CONTENTS.txt").open(encoding="ascii") as lines:
        for line in lines:
            check, size, name = line.split()
            if not re.fullmatch(r"[A-Za-z0-9_]+[.](py|md|csv)", name) or name in saved:
                raise ValueError("Invalid inventory")
            path = Path(name)
            if not path.is_file() or path.is_symlink():
                raise ValueError(f"Missing regular file {name}")
            blob = path.read_bytes()
            if str(len(blob)) != size or f"{crc32(blob):08x}" != check:
                raise ValueError(f"Inventory mismatch in {name}")
            saved[name] = blob
    if len(saved) != 23:
        raise ValueError("Incomplete inventory")
    for name, blob in saved.items():
        if name.endswith(".md"):
            for link in re.findall(r"\]\(([^)]+)\)", blob.decode("utf8")):
                if link not in saved and link != "CONTENTS.txt":
                    raise ValueError(f"Missing linked file {link}")
    return saved


def main() -> None:
    if not __debug__:
        raise SystemExit("Run without optimization to enable all independent checks")
    sys.dont_write_bytecode = True
    directory = Path(__file__).resolve().parent
    os.chdir(directory)
    sys.path.insert(0, str(directory))
    saved = inventory()

    import test_impact
    import audit_graph
    import audit_withdrawal
    import audit_recovery
    import withdrawal
    import recovery

    suite = unittest.defaultTestLoader.loadTestsFromModule(test_impact)
    result = unittest.TextTestRunner(verbosity=1).run(suite)
    if not result.wasSuccessful() or result.testsRun != 14 or result.skipped:
        raise SystemExit("Module checks failed")

    rebuilt = {"graph.csv": audit_graph.run()}
    rebuilt.update(withdrawal.run())
    rebuilt.update(recovery.run())
    if set(rebuilt) != {name for name in saved if name.endswith(".csv")}:
        raise ValueError("Incomplete reconstruction")
    for name, body in rebuilt.items():
        if body.encode("ascii") != saved[name]:
            raise ValueError(f"Reconstruction mismatch in {name}")
    print("Differential graph check passed. Nine tables reproduced byte for byte.", flush=True)
    audit_withdrawal.check()
    audit_recovery.check()

    if inventory() != saved:
        raise ValueError("Files changed during verification")
    print("PASS")


if __name__ == "__main__":
    main()
