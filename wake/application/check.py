"""Check measured behavior, including known counterexamples."""
import json
from pathlib import Path
from . import ledger, crash, evidence, shadow, environment


def main():
    expected = json.loads(Path(__file__).with_name("expected.json").read_text())
    actual = {}
    for group in (ledger, crash, evidence, shadow, environment):
        name = group.__name__.split(".")[-1]
        actual[name] = group.measure()
        print(name, json.dumps(actual[name]), flush=True)
    if json.dumps(actual, sort_keys=True) != json.dumps(expected, sort_keys=True):
        raise SystemExit("observations changed, inspect before reuse")
    print("5 groups reproduced, including negative cases")


if __name__ == "__main__":
    main()
