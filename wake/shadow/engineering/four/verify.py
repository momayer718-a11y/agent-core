"""Read-only replay of engineering tests, empirical estimates and finite proofs."""

import json
from pathlib import Path
from random import Random
import subprocess
import sys
import unittest

sys.dont_write_bytecode = True

import audit
import check_pairproof
import demo
import driver
import learned
import pairproof
import scoring
import settle
import test_pairproof
import transfer

HERE = Path(__file__).resolve().parent


def compare(name, text):
    if (HERE / name).read_bytes() != text.encode("utf-8"):
        raise ValueError(f"replay differs from {name}")


def compare_all(records):
    for name, body in records.items():
        compare(name, body)
    print("Rebuilt", ", ".join(records), flush=True)


def independent_subsets():
    """An injection exists iff some set of used returns reaches the last row."""
    rng = Random(402)
    for _ in range(5000):
        n = rng.randrange(2, 10)
        right = rng.randrange(n-1, n+3)
        graph = {str(i): [str(j) for j in range(right) if rng.random() < 0.33] for i in range(n)}
        focus = rng.choice(list(graph))
        allowed = [j for j in graph[focus] if rng.random() < 0.75]
        masks = {0}
        for key, choices in graph.items():
            candidates = allowed if key == focus else choices
            masks = {m | (1 << int(j)) for m in masks for j in candidates if not (m >> int(j)) & 1}
        out = pairproof.witness(graph, focus, allowed)
        if bool(masks) != (out is not None):
            raise ValueError("reachable-set disagreement")
        if out is not None and not (len(set(out.values())) == n and set(out) == set(graph)
                                    and out[focus] in allowed and all(out[x] in graph[x] for x in graph)):
            raise ValueError("bad witness")


def engineering():
    tests = unittest.defaultTestLoader.loadTestsFromModule(test_pairproof)
    result = unittest.TextTestRunner().run(tests)
    if not result.wasSuccessful() or result.testsRun != 13:
        raise ValueError("module tests")
    requests = list(demo.examples())
    program = (
        "import sys,json\n"
        "sys.path.insert(0, '.')\n"
        "from pairproof import witness\n"
        "print(json.dumps([witness(*a) for a in json.load(sys.stdin)]))"
    )
    raw = subprocess.run([sys.executable, "-B", "-I", "-S", "-O", "-c", program],
                         cwd=HERE, input=json.dumps(requests), text=True, check=True,
                         stdout=subprocess.PIPE).stdout
    if raw.strip() != json.dumps([pairproof.witness(*a) for a in requests]):
        raise ValueError("fresh-process witness differs")
    checks = check_pairproof.run()
    if [row["tests"] for row in checks] != [62208, 131072]:
        raise ValueError("incomplete enumeration")
    compare("checks.json", json.dumps(checks, indent=2, sort_keys=True) + "\n")
    independent_subsets()
    print("Passed: fresh process, 193280 injection comparisons, 5000 subset checks.", flush=True)


def verify():
    engineering()
    compare_all(driver.freeze())
    compare_all(scoring.develop())
    compare("states.json", learned.frozen())
    compare_all(transfer.run())
    compare_all(settle.run())
    audit.audit()
    print("PASS")


if __name__ == "__main__":
    verify()
