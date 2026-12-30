"""Offline verification. No writes, repository metadata, or external packages."""

import json
from pathlib import Path
import subprocess
import sys
import unittest

sys.dont_write_bytecode = True

import audit
import check_effects
import compression
import example
import learn
import test_effects
import transfer

HERE = Path(__file__).resolve().parent


def compare(name, content):
    expected = (HERE / name).read_bytes()
    if isinstance(content, str):
        content = content.encode("utf-8")
    if content != expected:
        raise ValueError(f"replay differs from {name}")


def child(args, data):
    return subprocess.run([sys.executable, "-B", "-I", "-S", *args], input=data, cwd=HERE,
                          check=True, stdout=subprocess.PIPE).stdout


def restart():
    # A fresh interpreter sees one snapshot and no earlier verdict.
    program = (
        "import json,sys\n"
        "sys.path.insert(0, '.')\n"
        "from effects import assess\n"
        "print(json.dumps(assess(*json.load(sys.stdin))))"
    )
    target = dict(id="item", target="tray", digest="a" * 64, revision=2)
    seen = []
    prefix = []
    for receipt in (None, ("left", "r1"), ("right", "r1"), ("right", "r2")):
        if receipt:
            prefix.append(dict(target, source=receipt[0], effect=receipt[1]))
        data = json.dumps([target, prefix]).encode()
        seen.append(json.loads(child(["-O", "-c", program], data)))
    if seen != [{"state": "unknown", "effects": []},
                {"state": "verified", "effects": ["r1"]},
                {"state": "verified", "effects": ["r1"]},
                {"state": "conflict", "effects": ["r1", "r2"]}]:
        raise ValueError("restart check")
    if example.snapshots()["wrong_target_same_effect"] != {"state": "conflict", "effects": ["r1"]}:
        raise ValueError("example check")


def verify():
    suite = unittest.defaultTestLoader.loadTestsFromModule(test_effects)
    result = unittest.TextTestRunner().run(suite)
    if not result.wasSuccessful() or result.testsRun != 12:
        raise ValueError("module tests")
    restart()
    compare("checks.json", json.dumps(check_effects.check(), indent=2, sort_keys=True) + "\n")
    print("Passed: fresh processes, 266305 valid snapshots and 24966 malformed suffixes.", flush=True)
    for filename, content in learn.train().items():
        compare(filename, content)
    compare("forecasts.txt", child(["inference.py"], (HERE / "rules.json").read_bytes()))
    print("Passed: training and blind forecast replay.", flush=True)
    for filename, content in transfer.score().items():
        compare(filename, content)
    compare("compression.csv", compression.compare())
    print("Passed: full scoring, witnesses, partitions and handoff ablations.", flush=True)
    audit.audit()
    print("PASS")


if __name__ == "__main__":
    verify()
