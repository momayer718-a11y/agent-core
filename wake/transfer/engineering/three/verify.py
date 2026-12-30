"""Replay the complete branch evidence in memory, then check it independently."""

from fractions import Fraction
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import unittest

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parent


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def integrity():
    lines = (ROOT/"SHA256.txt").read_text(encoding="utf-8").splitlines()
    files = set()
    for line in lines:
        digest, name = line.split("  ", 1)
        file = ROOT / name
        require(name not in files and Path(name).name == name and not file.is_symlink(), name)
        require(hashlib.sha256(file.read_bytes()).hexdigest() == digest, "changed file " + name)
        files.add(name)
    actual = {p.name for p in ROOT.iterdir() if p.suffix in (".md", ".py", ".csv", ".json")}
    require(files == actual, "manifest coverage mismatch")
    return lines


def cold_reads():
    table = {"0": {"r": ["n","1"]}, "1": {"r": ["y","1"]}, "2": {"r": ["n","2"]}}
    cmd = [sys.executable, "-I", "-B", "-c",
           "import runpy,sys,json; solve=runpy.run_path('lookahead.py')['diverge']; "
           "print(json.dumps(solve(*json.load(sys.stdin))))"]
    for states, expected in [(["0","2"], ["r","r"]), (["2","0"], ["r","r"]),
                             (["1"], None), (["2","1"], ["r"])]:
        result = subprocess.run(cmd, cwd=ROOT, input=json.dumps([table,states]),
                                capture_output=True, text=True, check=True)
        require(not result.stderr and json.loads(result.stdout)==expected, "cold read mismatch")


def economics(read):
    # Different denominators: per-script rotation versus group-level equal expected cost.
    for h in (6,12):
        scores = {(r["device"], r["mode"], r["policy"]):r for r in read("scores"+str(h))}
        for key,r in scores.items():
            require(int(r["ticks"])==int(r["runs"])*h, key)
            require(int(r["ticks"])==int(r["kept"])+int(r["remaining"])+int(r["withheld"]),key)
            require(int(r["old_wrong"])==int(r["saved"])+int(r["remaining"]),key)
            require(int(r["old_correct"])==int(r["cost"])+int(r["kept"]),key)
            require(int(r["first_runs"])==int(r["early"])+int(r["onsite"])+int(r["passed_T"]),key)
            require(r["unanswered"]==r["pending"]=="0",key)
        denominator = sum(int(r["ticks"]) for k,r in scores.items() if k[-1]=="one")
        require(denominator == {6:688128, 12:2162688}[h], "clock count")
    for r in read("budget12"):
        device, target, policy = r["device"],r["target"],r["policy"]
        arms = [target, "clean"] + (["decoy"] if target=="single" else [])
        costs = {p:sum(int(scores[device,m,p]["cost"]) for m in arms) for p in ("one","free")}
        budget, cost = min(costs.values()), costs[policy]
        hits = int(scores[device,target,policy]["early"])
        want = Fraction(hits*budget,cost) if cost else Fraction(hits)
        require((int(r["cost"]),int(r["budget"]),Fraction(r["expected_early"]))==(cost,budget,want),r)


def main():
    if not __debug__:
        raise SystemExit("Use the ordinary interpreter for the full research audit.")
    before = integrity()
    import audit_caps
    import audit_records
    import complete_words
    import freeze
    import longer
    import test_lookahead
    import trials
    import variants

    tests = unittest.defaultTestLoader.loadTestsFromModule(test_lookahead)
    result = unittest.TextTestRunner(verbosity=1).run(tests)
    require(result.wasSuccessful() and result.testsRun==18 and not result.skipped, "contract tests")
    cold_reads()
    generated = set()

    def match(name, body):
        require(name not in generated, name)
        require((ROOT/name).read_bytes()==body.encode("utf-8"), "replay failed "+name)
        generated.add(name)

    match("words.csv", complete_words.records())
    print("18 tests, four fresh processes and 331712 word comparisons passed",flush=True)
    for module in (trials, freeze, longer, variants):
        print("Replaying", module.__name__, flush=True)
        for name, body in module.records().items():
            match(name,body)
    require(generated=={p.name for p in ROOT.iterdir() if p.suffix in (".csv",".json")}, "missing data")
    print(len(generated), "data files reproduced byte-for-byte",flush=True)
    economics(audit_records.read)
    audit_records.audit()
    audit_caps.audit()
    require(integrity()==before, "input changes")
    print("PASS", len(before), "files checked before and after",flush=True)


if __name__ == "__main__":
    main()
