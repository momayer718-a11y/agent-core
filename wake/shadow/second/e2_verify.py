"""Rebuild in temporary directories using only this directory and Python 3.14."""
from collections import Counter
from copy import deepcopy
import json
from pathlib import Path
import tempfile
import sys

from paired import compare
from probes import probe
from scenes import DIRECTED, METHODS, SEEDS, wire
from trial import HERE, checksum, dumps, run

BLIND = [2703806471549705, 749658951178632, 618031611378883, 1481857933839717]
TRUTH = {"one": "once", "none": "zero", "two": "repeat", "wrong": "mismatch"}


def unique(pairs):
    if len(dict(pairs)) != len(pairs):
        raise ValueError("duplicate key")
    return dict(pairs)


def load(name):
    return json.loads((HERE / (name + ".json")).read_bytes(), object_pairs_hook=unique)


def match(actual, expected, name):
    if dumps(actual) != dumps(expected):
        raise ValueError("mismatch: " + name)


def cross_count(rows, key):
    # Independent of score.py. Use the action schedule and the advice prefix.
    method, _, wait = key.partition("+")
    totals = Counter()
    for row in rows:
        truth = TRUTH[row["scene"]["action"]]
        assert row["actual"] == truth
        assert row["initial"]["claim"] == row["initial"]["echo"]
        assert row["initial"]["removed"].startswith("unknown:")
        assert all(s in ("unknown:gap", "unknown:watermark") for s in row["path"][:-1])
        assert len(row["path"]) == 5 or row["path"][-1] not in ("unknown:gap", "unknown:watermark")
        steps = row["path"][:int(wait)+1] if wait else [row["initial"][method]]
        result, detail = steps[-1].split(":")
        totals[(truth == "once", result)] += 1
        totals["wait"] += len(steps)-1
        totals["no_read"] += steps.count("unknown:permission")
        if method in ("a_bound", "bound", "removed") and result != "unknown":
            assert (detail == "once") == (result == "use")
            totals["wrong_basis"] += int(detail != truth)
            if not row["scene"]["upstream"]:
                assert detail == truth
                totals["supported"] += 1
    a, b, c, d, e, f = [totals[g, v] for g in (True, False) for v in ("use", "deny", "unknown")]
    assert a+b+c+d+e+f == len(rows)
    return dict(n=len(rows), valid=a+b+c, invalid=d+e+f, use_good=a, use_bad=d,
                stop_good=b+c, stop_bad=e+f, deny_good=b, deny_bad=e, unknown_good=c,
                unknown_bad=f, decided=a+b+d+e, supported=totals["supported"],
                wrong_basis=totals["wrong_basis"], wait=totals["wait"],
                rounds=len(rows)+totals["wait"], reads=len(rows)+totals["wait"]-totals["no_read"])


def integrity_tests(batch):
    rejected = []
    for bad in ("actual", "missing-row", "advice", "score"):
        sample = deepcopy(batch)
        if bad == "actual":
            sample["rows"][0]["actual"] = "repeat"
        elif bad == "missing-row":
            sample["rows"].pop()
        elif bad == "advice":
            sample["rows"][0]["initial"]["bound"] = "deny:zero"
        else:
            sample["counts"]["all"]["bound"]["use_bad"] = 0
        try:
            match(sample, batch, bad)
        except ValueError:
            rejected.append(bad)
    assert len(rejected) == 4
    return rejected


def rebuild():
    if not __debug__:
        raise SystemExit("Enable assertions")
    assert checksum((HERE / "freeze.json").read_bytes()) == (
        "b8147e15dddb11e6149a9a0fc84a68a70c431ac57d34c57abff4a4536374c8dc")
    # The separate v1 run is not part of the v2 denominator. Pin its archived witness.
    assert checksum((HERE / "legacy.json").read_bytes()) == (
        "207c7509e5602ddba748647bd48fa40813cf9dff828482736dadece82a2cfe08")
    for seed in SEEDS:
        for method in METHODS:
            for t in range(5):
                assert dumps(wire(seed, DIRECTED[0], method, t)) == dumps(wire(seed, DIRECTED[6], method, t))
    rows = []
    with tempfile.TemporaryDirectory() as folder:
        root = Path(folder)
        negative = probe(root)
        match(negative, load("probes"), "probes")
        for name, seeds in (("directed", list(SEEDS)), ("blind", BLIND)):
            dest = root / name
            dest.mkdir()
            rebuilt = run(name, seeds, dest)
            match(rebuilt, load(name), name)
            if name == "directed":
                damaged = integrity_tests(rebuilt)
            rows.extend(rebuilt["rows"])
    assert len(rows) == len({row["id"] for row in rows}) == 168
    match(compare(rows), load("paired"), "paired")
    from score import summarize
    tables = summarize(rows)
    for group in ("all", "intact", "upstream_loss"):
        subset = [r for r in rows if group == "all" or r["scene"]["upstream"] == (group == "upstream_loss")]
        for key, values in tables[group].items():
            match(cross_count(subset, key), values, group + "/" + key)
    for seed, table in tables["by_seed"].items():
        subset = [r for r in rows if r["seed"] == int(seed)]
        assert len(subset) == 24
        for key, values in table.items():
            match(cross_count(subset, key), values, key)
    return dict(counts={k: tables[k] for k in ("all", "intact", "upstream_loss")},
                terminal=Counter(r["path"][-1] for r in rows),
                wait_histogram=Counter(str(len(r["path"])-1) for r in rows),
                false_use=[r["id"] for r in rows if r["actual"] != "once" and r["path"][-1] == "use:once"],
                false_denial=[r["id"] for r in rows if r["actual"] == "once" and r["path"][-1].startswith("deny:")],
                rejected_inputs=negative["refused"], recovered_controls=negative["clean_controls"],
                rejected_result_changes=damaged)


if __name__ == "__main__":
    if sys.argv[1:] == ["--batches-only"]:
        print(json.dumps(rebuild()["counts"]["all"]["bound+4"], sort_keys=True))
        raise SystemExit(0)
    if sys.argv[1:]:
        raise SystemExit("Expected no arguments or --batches-only")
    results = rebuild()
    summary = load("summary")
    match(results, summary["results"], "summary")
    assert summary["status"] == "complete"
    assert [summary[k] for k in ("planned", "returned", "sealed")] == [0, 0, 0]
    assert summary["program_scenarios"] == {"directed": 72, "blind": 96, "total": 168}
    assert all(summary[k] for k in ("scope", "finding", "question", "replay"))
    print("PASS 72 directed + 96 blind, two passes, 24 refusals, 23 controls, 4 result mutations")
    print(json.dumps(results["counts"]["all"]["bound+4"], sort_keys=True))
