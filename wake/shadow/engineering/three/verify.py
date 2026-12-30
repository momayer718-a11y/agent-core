"""Read-only replay. Run with python3.14 -B verify.py in a copy of this folder."""

import json
from pathlib import Path
import subprocess
import sys
import unittest

sys.dont_write_bytecode = True

import audit
import blind
import check_firstloss
import cycles
import evaluation
import margins
import observer
import sample
import series
import test_certificate
import test_firstloss

HERE = Path(__file__).resolve().parent


def compare(name, text):
    if text.encode("utf-8") != (HERE / name).read_bytes():
        raise ValueError(f"replay differs from {name}")


def as_json(value):
    return json.dumps(value, indent=2, sort_keys=True) + "\n"


def restart():
    code = (
        "import sys,json\n"
        "sys.path.insert(0, '.')\n"
        "from firstloss import score\n"
        "print(json.dumps(score(json.load(sys.stdin))))"
    )
    for item, wanted in zip(sample.sample(), ([2, 4], [4], [2]), strict=True):
        _, rows, expected = item
        data = subprocess.run([sys.executable, "-B", "-I", "-O", "-S", "-c", code],
                              cwd=HERE, input=json.dumps(rows), text=True, check=True,
                              stdout=subprocess.PIPE).stdout
        if json.loads(data) != expected or expected["first"] != wanted:
            raise ValueError("fresh-process result")


def verify():
    suite = unittest.TestSuite(unittest.defaultTestLoader.loadTestsFromModule(module)
                               for module in (test_firstloss, test_certificate))
    tests = unittest.TextTestRunner().run(suite)
    if not tests.wasSuccessful() or tests.testsRun != 23:
        raise ValueError("unit tests")
    restart()
    checks = check_firstloss.check()
    if sum(r["valid"] for r in checks) != 111151 or sum(r["rejected_suffixes"] for r in checks) != 2744:
        raise ValueError("snapshot counts")
    compare("checks.json", as_json(checks))
    print("Passed: fresh processes, 111151 complete inputs and 2744 invalid suffixes.", flush=True)

    past = series.training()
    compare("training.json", as_json(past))
    compare("rules.json", as_json(observer.learn(past)))
    compare("decisions.csv", blind.record())
    print("Passed: old rule and all 16416 decision records.", flush=True)
    for rebuild in (evaluation.evaluate, margins.run, cycles.run):
        artifacts = rebuild()
        for name, content in artifacts.items():
            compare(name, content)
        print("Rebuilt", ", ".join(artifacts), flush=True)
    audit.audit()
    print("PASS")


if __name__ == "__main__":
    verify()
