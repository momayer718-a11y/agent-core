"""Rebuild both batches in private scratch space. No network or prior checkout needed."""
from copy import deepcopy
import json
from pathlib import Path
import sys
import tempfile

from contrasts import comparisons
from independent import equal, table, verify_batch
from interface_tests import exercise, example
from preflight import calibrate
from runner import run, sources
from witnesses import witnesses
from world import DEV, digest, encode, schedule

ROOT = Path(__file__).resolve().parent
PIN = {
    "manifest": "9e5919c5aed552239f9501e383f52f0878b8eed4d76ad3b7727a5868c0832da5",
    "frozen": "ab097b125a05d8a72dafa4850f2d676045ad682a602619dc4547d2fda60c7dd2",
    "finite": "cacc26b7959c255e7bf158d53027d321c74459735614c4cf3e80f94a732e1d23",
}


def unique(pairs):
    if len(dict(pairs)) != len(pairs):
        raise ValueError("duplicate key")
    return dict(pairs)


def load(name):
    raw = (ROOT / (name + ".json")).read_bytes()
    if name in PIN:
        equal(digest(raw), PIN[name], name)
    return json.loads(raw, object_pairs_hook=unique)


def tamper_tests(cases, logs, artifact):
    # Check the same independent verifier against deliberately broken copies.
    rejected = []
    for test in ("duplicate", "missing", "wrong-fact", "fabricated-support",
                 "missing-method", "future-label", "changed-closure", "wrong-cost"):
        evidence = deepcopy(artifact)
        trace = dict(logs)
        trace["D1.01"] = deepcopy(trace["D1.01"])
        rows = evidence["rows"]
        log = trace["D1.01"]["cross"]
        if test == "duplicate":
            rows[1] = rows[0]
        elif test == "missing":
            del rows[1]
        elif test == "wrong-fact":
            rows[0]["fact"] = "zero"
        elif test == "fabricated-support":
            rows[0]["answers"]["single"]["supported"] = True
        elif test == "missing-method":
            del trace["D1.01"]["full"]
        elif test == "future-label":
            log["start"]["fact"] = "once"
        elif test == "changed-closure":
            log["turns"][0]["reply"]["data"]["A"]["closed"][1][1] = None
        else:
            rows[0]["answers"]["lookup"]["reads"] += 1
        try:
            verify_batch(cases, trace, evidence)
        except ValueError:
            rejected.append(test)
    assert len(rejected) == 8
    return rejected


def rebuild(run_finite=False):
    if not __debug__:
        raise SystemExit("Enable assertions")
    manifest = load("manifest")
    equal(sources(), load("frozen"), "frozen code")
    equal(DEV, manifest["development_seeds"], "development seeds")
    seeds = load("blind_seeds")
    equal(digest((ROOT / "blind_seeds.json").read_bytes()), manifest["seed_commitment"], "seed seal")
    assert len(set(DEV + seeds)) == 7
    rows, checked, repeated = [], 0, {}
    with tempfile.TemporaryDirectory() as temp:
        root = Path(temp)
        room = root / "empty"
        room.mkdir(mode=0o700)
        equal(calibrate(room), load("calibration"), "preflight")
        for batch, values in (("dev", DEV), ("blind", seeds)):
            cases = schedule(batch, values)
            initial = encode(cases)
            equal({"n": len(cases), "sha256": digest(initial)}, manifest[batch], batch + " seal")
            sealed = root / (batch + ".sealed")
            sealed.write_bytes(initial)
            sealed.chmod(0o400)
            dest = root / batch
            replayed = run(batch, sealed, dest)
            evidence = load(batch)
            equal(replayed, evidence, batch + " publication")
            one = (dest / "pass1.json").read_bytes()
            assert one == (dest / "pass2.json").read_bytes()
            logs = json.loads(one, object_pairs_hook=unique)
            checked += verify_batch(cases, logs, evidence)
            rows.extend(replayed["rows"])
            repeated[batch] = digest(one)
            if batch == "dev":
                changes = tamper_tests(cases, logs, evidence)
                pairs = witnesses(logs, room)
                equal(pairs, load("witnesses"), "witnesses")
                log = logs["D1.05"]["lookup"]
                interface = exercise(room, log)
                equal(interface, load("interface"), "interface probes")
                for name, data in zip(("example", "responses"), example(log), strict=True):
                    assert (ROOT / (name + ".jsonl")).read_bytes() == data
    assert len({r["id"] for r in rows}) == len(rows) == 288 and checked == 3168
    paired = comparisons(rows)
    equal(paired, load("contrasts"), "paired counts")
    from scoring import summarize
    stats = summarize(rows)
    equal(stats["all"], table(rows), "combined")
    for model in ("bounded", "open"):
        equal(stats[model], table([r for r in rows if r["model"] == model]), model)
    finite = load("finite")
    if run_finite:
        from finite import checks
        equal(checks(), finite, "finite tests")
    boundary = pairs["assumption_probes"]
    return dict(counts=stats, verified_methods=checked, transcript_sha256=repeated,
                paired=paired["sizes"], lookup_reasons=paired["lookup_reasons"],
                false_stop_reasons=paired["false_stop_reasons"], matched_pairs=len(pairs["pairs"]),
                full_observation_pairs=sum("all_channels_sha256" in r for r in pairs["pairs"]),
                boundary=dict(n=len(boundary),
                              false_use=sum(r["actual"] != "once" and r["forced"]["decision"] == "use"
                                            for r in boundary),
                              false_denial=sum(r["actual"] == "once" and r["forced"]["decision"] == "deny"
                                               for r in boundary),
                              unsupported_correct=sum(r["actual"] == r["forced"]["reason"] for r in boundary)),
                refused_inputs=interface["refused"], clean_controls=interface["clean_rechecks"],
                rejected_changes=changes, finite_sizes={k: sum(v.values()) for k, v in finite.items()})


if __name__ == "__main__":
    args = sys.argv[1:]
    if args not in ([], ["--batches-only"], ["--finite"]):
        raise SystemExit("Expected no options, --batches-only, or --finite")
    results = rebuild("--finite" in args)
    if args == ["--batches-only"]:
        print(json.dumps(results, indent=2))
        raise SystemExit(0)
    summary = load("summary")
    equal(summary["results"], results, "summary")
    equal(summary["program_scenarios"], {"dev": 96, "blind": 192, "total": 288}, "denominators")
    equal([summary[k] for k in ("planned", "returned", "sealed")], [0, 0, 0], "seats")
    assert summary["status"] == "complete" and all(summary[k] for k in ("scope", "finding", "question", "replay"))
    print("PASS 96 dev + 192 blind | 3168 consultations x 2 | 12 pairs | 29 refusals | 8 mutations")
    print("finite:", "replayed" if args else "archive checked, add --finite to recompute")
    print(json.dumps(results["counts"]["all"]["lookup"], sort_keys=True))
