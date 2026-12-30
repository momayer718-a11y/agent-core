"""Run the standalone checks and compare all measured records byte for byte."""

import doctest
import json
from pathlib import Path
import subprocess
import sys
import unittest

import frontier
import test_frontier
import test_forecast

HERE = Path(__file__).resolve().parent


def require(ok, why):
    if not ok:
        raise AssertionError(why)


def replay(name, *args):
    raw = subprocess.check_output([sys.executable, "-BS", *args], cwd=HERE)
    require(raw == (HERE / name).read_bytes(), "record differs: " + name)
    print("OK", name, flush=True)
    return json.loads(raw)


def reopen():
    # Each snapshot travels through JSON into its own interpreter.
    probe = """
import json, runpy, sys
locate = runpy.run_path("frontier.py")["locate"]
graph, missing = json.load(sys.stdin)
print(json.dumps(locate(graph, missing), sort_keys=True))
"""
    graph = {"out": ["work", "permit"], "work": ["part"], "part": [], "permit": [], "side": []}
    cases = [
        (["work", "permit", "part", "out"], ["part", "permit"]),
        (["work", "permit", "out"], ["permit", "work"]),
        (["work", "permit", "out"], ["permit", "work"]),
        (["out", "permit"], ["permit"]),
        (["out"], ["out"]),
        ([], []),
    ]
    for missing, expected in cases:
        raw = subprocess.check_output([sys.executable, "-IBS", "-c", probe], cwd=HERE,
                                      input=json.dumps([graph, missing]).encode("ascii"))
        view = json.loads(raw)
        require(view["out"] == expected and not view["side"] and len(view) == len(graph),
                "reopened projection")
    print("OK fresh snapshots", len(cases), flush=True)


def main():
    tests = unittest.TestSuite(unittest.defaultTestLoader.loadTestsFromModule(m)
                               for m in (test_frontier, test_forecast))
    result = unittest.TextTestRunner().run(tests)
    require(result.wasSuccessful() and not result.skipped and result.testsRun == 16, "unit tests")
    example = doctest.testmod(frontier)
    require(not example.failed and example.attempted == 3, "example")
    reopen()

    check = replay("audit.json", "audit.py")
    print("DAG snapshots", sum(row["snapshots"] for row in check["census"]), flush=True)
    orders = replay("orders.json", "orders.py")
    alt = replay("order_check.json", "order_check.py")
    require(all(alt[m][k] == v for m, row in orders["nonempty"].items() for k, v in row.items()),
            "transition recount")
    replay("development.json", "-c",
           "import holdout,json; print(json.dumps(holdout.measure(5), indent=2, sort_keys=True))")
    held = replay("holdout.json", "holdout.py")
    require(not any(held["oracle_mismatches"].values()), "oracle checks")
    dev = json.loads(subprocess.check_output(
        [sys.executable, "-BS", "replay_regions.py", "--development"], cwd=HERE))
    regional = replay("regions.json", "replay_regions.py")
    for sample in (dev, regional["six"]):
        require(all(sample["stream_matches"].values()) and sample["two_flip_scores_match"],
                "independent reconstruction")
    nine = regional["nine"]
    require(nine["counts"]["different_predictions"] == 0, "family bounds and winners")
    require(nine["first_split_reversal"] is not None, "missing counterexample")
    for k, trial in held["by_flips"].items():
        rec = trial["methods"]["joint"]
        print("Changes", k, "joint correct/wrong/abstained", rec["correct"], rec["wrong"], rec["abstain"])
    print("OK offline replay")


if __name__ == "__main__":
    main()
