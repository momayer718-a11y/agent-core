"""Rebuild the synthetic evidence offline. Outputs go only to the console."""

from hashlib import sha256
from pathlib import Path
import sys
import unittest

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parent
MANIFEST = ROOT / "SHA256SUMS.txt"


def inventory():
    listed = sorted(ROOT.iterdir())
    if (len(listed) != 72 or MANIFEST not in listed or
            any(p.is_symlink() or not p.is_file() for p in listed)):
        raise SystemExit("manifest mismatch: missing, extra or nonregular entry")
    stamps = {p.name: sha256(p.read_bytes()).hexdigest() for p in listed}
    exact = "".join(stamps[p.name] + "  " + p.name + "\n" for p in listed if p != MANIFEST)
    if exact.encode("utf-8") != MANIFEST.read_bytes():
        raise SystemExit("manifest mismatch: changed bytes")
    return stamps


def main():
    first = inventory()
    sys.path.insert(0, str(ROOT))
    print("manifest verified", len(first), "files", flush=True)
    suite = unittest.defaultTestLoader.loadTestsFromNames(
        ["test_jobtime", "test_arena", "test_review"])
    result = unittest.TextTestRunner(verbosity=1).run(suite)
    if not result.wasSuccessful() or result.testsRun != 25 or result.skipped:
        raise SystemExit("test suite incomplete")

    from audit_jobtime import check
    from jobtime import measure
    from experiment import development
    from held import holdout, rescore
    from residue import residue
    from threshold import new_study
    from crosscheck import audit
    from origins import origins

    print("calendar pairs", check(measure), flush=True)
    original = {p.name: p.read_bytes() for p in ROOT.glob("*.csv")}
    verified = set()

    def compare(items):
        for k, v in items.items():
            if k in verified or original.get(k) != v:
                raise SystemExit("reconstruction mismatch: " + k)
            verified.add(k)
        print("reproduced", len(verified), "tables", flush=True)

    dev = development()
    compare(dev)
    compare(holdout())
    compare(rescore(dev))
    compare(residue(original))
    compare(new_study())
    compare(audit(original, verbose=True))
    compare(origins(original))
    if verified != set(original) or len(verified) != 45:
        raise SystemExit("unexamined evidence")
    if first != inventory():
        raise SystemExit("archive changed during audit")
    print("OK | 10,872 settings | 3,472 periodic first waits | 2,542,464 budget matches")
    print("All 45 tables reproduced, independent audit passed, input bytes unchanged.")


if __name__ == "__main__":
    main()
