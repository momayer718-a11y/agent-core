"""Offline, read-only, full evidence rebuild. Run with Python and -B."""

import doctest
import json
from pathlib import Path
import subprocess
import sys
import unittest

import audit
import experiment
import pairs
import reference
import second
import shifts
import support
import transfer

HERE = Path(__file__).resolve().parent


def check(ok, label):
    if not ok:
        raise AssertionError(label)


def compare(name, rebuilt):
    check((HERE / name).read_bytes() == rebuilt, "different evidence: " + name)


def summary(name, result):
    compare(name + ".json", (json.dumps(result, sort_keys=True, indent=2) + "\n").encode("ascii"))


def contract():
    names = ["test_support", "test_clocks", "test_consensus", "test_transfer", "test_periodic", "test_reference"]
    cases = unittest.defaultTestLoader.loadTestsFromNames(names)
    verdict = unittest.TextTestRunner(verbosity=1).run(cases)
    check(verdict.wasSuccessful() and not verdict.skipped and verdict.testsRun == 38, "tests")
    examples = doctest.testmod(support)
    check(not examples.failed and examples.attempted == 3, "examples")

    script = """
import sys, json
sys.path.insert(0, ".")
from support import support
try:
    print(json.dumps(support(json.load(sys.stdin))))
except ValueError:
    print("null")
"""
    full = {"a": ["x", "y"], "b": ["x", "y"], "c": ["x", "y", "z"]}
    short = dict(full, c=["x", "y"], d=["s", "t"])
    ordered = {k: v[::-1] for k, v in reversed(full.items())}
    cases = [(full, support.support(full)), (ordered, support.support(full)),
             (short, {"one": None, "possible": {k: [] for k in short}, "shortage": ["a", "b", "c"]}),
             (full, support.support(full)), ({"x": ["x", "x"]}, None), ({"x": [True]}, None)]
    for data, expected in cases:
        response = subprocess.run([sys.executable, "-IBS", "-c", script], cwd=HERE,
                                  input=json.dumps(data), text=True, capture_output=True, check=True)
        check(not response.stderr and json.loads(response.stdout) == expected, "fresh interpreter")
    print("38 tests, 3 examples and 6 fresh invocations passed", flush=True)
    result = audit.measure()
    summary("audit", result)
    check(result["totals"]["graphs"] == 74963, "graph count")
    print("Exhaustive support and large construction checks passed", flush=True)


def rebuild(grid):
    if grid.length == 9:
        runner = experiment.first if grid.mode == "first" else second.measure
        result, records = runner(grid.engine)
    else:
        runner = transfer if grid.length == 11 else shifts
        result, records = runner.measure(grid.engine, grid.mode)
    summary(grid.name, result)
    files = []
    for i, blob in enumerate(experiment.parts(records)):
        name = f"{grid.name}_{i:02}.jsonl"
        compare(name, blob)
        files.append(name)
    check(result["groups"]["all"]["runs"] == grid.n, "study size")
    return files


def research():
    parts = []
    for grid in reference.grids():
        parts.extend(rebuild(grid))
        print(grid.name, grid.n, "tracks: summary, receipts and timing digest match", flush=True)
    check(len(set(parts)) == len(parts) == 32, "record partitions")
    summary("pairs", pairs.measure())
    print("Station swaps, name changes and external copies verified", flush=True)
    independent = reference.measure()
    summary("reference", independent)
    check((len(independent["studies"]), independent["runs"], independent["requests"]) ==
          (22, 94392, 1258632), "independent coverage")
    print("Independent physical reconstruction, causal scoring and prefix bounds passed", flush=True)


if __name__ == "__main__":
    contract()
    research()
    print("OK: 25 JSON summaries and 32 JSONL partitions rebuilt without writing files")
