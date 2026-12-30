"""Read-only offline check. Copy only this directory and run python3.14 -B verify.py."""

from hashlib import sha256
import os
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parent
MANIFEST = "SHA256SUMS.txt"
sys.dont_write_bytecode = True


def snapshot():
    state = {}
    for path in sorted(ROOT.iterdir()):
        if path.is_symlink() or not path.is_file():
            raise ValueError("unexpected entry " + path.name)
        info = path.stat()
        state[path.name] = (sha256(path.read_bytes()).hexdigest(), info.st_size,
                            info.st_mtime_ns, info.st_mode)
    lines = "".join(f"{fields[0]}  {name}\n" for name, fields in state.items() if name != MANIFEST)
    if MANIFEST not in state or (ROOT / MANIFEST).read_bytes() != lines.encode("ascii"):
        raise ValueError("manifest mismatch")
    return state


def check_bytes(generated, done):
    for name, data in generated.items():
        if name in done or (ROOT / name).read_bytes() != data:
            raise ValueError("reconstruction mismatch " + name)
        done.add(name)


def paired_silence():
    from audit_plant import records, equal

    totals = {mode: [0] * 9 for mode in ("steady", "swap")}
    table_names = ("hold_pre", "hold_at", "hold_seen")
    for early, at, seen in zip(*(records(k) for k in table_names), strict=True):
        if seen["change"] in totals:
            for t, q in enumerate(at["requests"]):
                flag = 1 << "ABC".index(q)
                totals[seen["change"]][t] += int(bool(flag & int(early["wall"][t])))
    equal(totals["steady"], totals["swap"], "paired wall decisions by tick")
    score, = (r for r in records("totals") if (r["stage"], r["panel"], r["method"])
              == ("hold", "swap", "wall"))
    equal(totals["steady"][-1], int(score["early"]), "last tick in the two conditions")
    equal(int(score["early"]) * int(score["scale"]) >
          max(int(score["route_first"]), int(score["cycle_first"])), True, "swap counterexample")
    print("normal and swap, same wall holds at each tick", totals["steady"], flush=True)


def rebuild(stage, done):
    import drive
    import extension
    import holdout
    import plant
    import scoring

    if stage == "dev":
        orders, model, methods = plant.development(), Path("frozen.json").read_bytes(), ()
    else:
        orders, model, methods = holdout.words(), holdout.model(), extension.ADDED
    streams = drive.run(orders, stage, model, methods)
    check_bytes(streams, done)
    check_bytes(scoring.evaluate(streams, stage, methods), done)
    print("staged replay", stage, "and all scores byte-identical", flush=True)


def main():
    os.chdir(ROOT)
    original = snapshot()
    print("manifest OK", len(original), "files including manifest", flush=True)
    import audit_cadence
    import audit_frontier
    import audit_plant
    import audit_scores
    import cadence
    import files
    import frontier
    import holdout
    import rollup

    tests = unittest.defaultTestLoader.loadTestsFromNames(["test_cadence", "protocol_checks"])
    outcome = unittest.TextTestRunner().run(tests)
    if not outcome.wasSuccessful() or outcome.testsRun != 16 or outcome.skipped:
        raise ValueError("tests failed or incomplete")
    audit_cadence.check(cadence.overdue)
    done = set()
    check_bytes(files.training(), done)
    check_bytes(holdout.training(), done)
    audit_plant.check_training()
    for stage in ("dev", "hold"):
        rebuild(stage, done)
        audit_plant.check_deployment(stage)
        audit_scores.check(stage)
    check_bytes(rollup.combined(), done)
    audit_scores.check_totals()
    paired_silence()
    check_bytes(frontier.compute(), done)
    audit_frontier.check()
    tables = {n for n in original if n.endswith((".csv", ".json"))}
    if done != tables:
        raise ValueError("missing or excess reconstruction")
    if snapshot() != original:
        raise ValueError("input changed")
    print("PASS", len(done), "reconstructed data files, independent checks match, inputs unchanged")


if __name__ == "__main__":
    main()
