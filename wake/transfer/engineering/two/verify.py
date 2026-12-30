"""Read-only, offline replay and independent verification using standard Python."""

import hashlib
import json
from pathlib import Path
import subprocess
import sys
import unittest

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parent


def manifest():
    entries = {}
    for line in (ROOT / "SHA256.txt").read_text(encoding="utf-8").splitlines():
        digest, name = line.split("  ", 1)
        path = ROOT / name
        if name in entries or Path(name).name != name or path.is_symlink():
            raise ValueError("invalid manifest entry", name)
        if hashlib.sha256(path.read_bytes()).hexdigest() != digest:
            raise ValueError("changed file", name)
        entries[name] = digest
    expected = {p.name for p in ROOT.iterdir() if p.suffix in {".py", ".md", ".json", ".csv"}}
    if expected != set(entries):
        raise ValueError("incomplete file list", expected.symmetric_difference(entries))
    return entries


def same(name, generated):
    if (ROOT / name).read_bytes() != generated.encode("utf-8"):
        raise ValueError("generated data mismatch", name)


def reopened():
    cmd = [sys.executable, "-I", "-B", "-c",
           "import sys,json,runpy; f=runpy.run_path('residue.py')['predict']; "
           "print(json.dumps(f(*json.load(sys.stdin))))"]
    table = {"idle": {"send": ["ok", "done"], "view": ["open", "idle"]},
             "done": {"send": ["again", "done"], "view": ["closed", "done"]}}
    record = ["send", "ok"]
    tests = [([[None, None]], ["done", "idle"], ["closed", "open"]),
             ([record], ["done"], ["closed"]), ([record], ["done"], ["closed"]),
             ([record, record], [], [])]
    for history, states, outputs in tests:
        data = json.dumps([table, ["idle"], history, "view"])
        result = subprocess.run(cmd, cwd=ROOT, input=data, capture_output=True, text=True, check=True)
        if result.stderr or json.loads(result.stdout) != {"states": states, "outputs": outputs}:
            raise ValueError("fresh process read failed", history)


def main():
    if not __debug__:
        raise SystemExit("Use the normal interpreter for research assertions.")
    entries = manifest()
    import all_prefix
    import audit_graph
    import audit_rules
    import clocks
    import complete_paths
    import missing
    import score
    import sensor
    import test_residue
    import train

    suite = unittest.defaultTestLoader.loadTestsFromModule(test_residue)
    result = unittest.TextTestRunner(verbosity=1).run(suite)
    if not result.wasSuccessful() or result.testsRun != 19 or result.skipped:
        raise RuntimeError("contract failure")
    reopened()
    same("small_grid.csv", complete_paths.exhaustive())
    print("Passed 19 tests, four fresh interpreters, 241152 exact comparisons", flush=True)
    generated = {"small_grid.csv"}
    for module in (missing, sensor, clocks, train, score, all_prefix):
        print("Replaying", module.__name__, flush=True)
        for name, data in zip(module.FILES, module.records(), strict=True):
            target = name if "." in name else name + ".csv"
            same(target, data)
            generated.add(target)
    if generated != {key for key in entries if key.endswith((".csv", ".json"))}:
        raise ValueError("missing replay")
    print("Reproduced", len(generated), "data files byte for byte", flush=True)
    audit_graph.audit()
    sys.stdout.flush()
    audit_rules.audit()
    if manifest() != entries:
        raise ValueError("manifest changed")
    print("PASS", len(entries), "files checked before and after")


if __name__ == "__main__":
    main()
