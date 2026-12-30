"""Reissue the exact development jobs, preserving all original decisions."""

import json
from pathlib import Path
import sys

from experiment import experiment, output
from plant import development
from score import require

HERE = Path(__file__).resolve().parent


def archived(name):
    for path in sorted(HERE.glob(name + "_*.jsonl")):
        with path.open("rb") as stream:
            for line in stream:
                yield json.loads(line)


def compare(engine, records):
    transitions = {
        label: dict(both_same=0, reversed=0, withdrawn=0, gained=0, neither=0,
                    gained_exact=0, gained_T=0, gained_F=0)
        for label in ("single_to_concur", "concur_to_infer")
    }
    for before, after in zip(archived(engine), records, strict=True):
        require(before["start"] == after["start"] and before["old"] == after["old"], "new case order")
        for a, b in zip(before["tracks"], after["tracks"], strict=True):
            require(a[:2] == b[:2] and a[2] == b[2][:3], "different clocks")
            for i, (x, y) in enumerate(zip(a[3], b[3], strict=True), 1):
                left, right = before["codes"][x[-1]], after["codes"][y[-1]]
                require(x[:-1] == y[:-1] and left == right[:len(left)], "changed event or old receipt")
                for label, j, k in (("single_to_concur", 7, 13), ("concur_to_infer", 13, 15)):
                    old, new = right[j + y[0]], right[k + y[0]]
                    count = transitions[label]
                    if old < 0 and new >= 0:
                        count["gained"] += 1
                        count["gained_exact"] += new == y[7] + 4 * (y[5] > 5)
                        count["gained_T"] += i == b[1][0]
                        count["gained_F"] += i == b[1][1]
                    elif old < 0:
                        count["neither"] += 1
                    elif new < 0:
                        count["withdrawn"] += 1
                    else:
                        count["both_same" if new == old else "reversed"] += 1
    return transitions


def measure(engine):
    result, records = experiment(engine, development(engine), worker="consensus.py")
    baseline = json.loads((HERE / (engine + ".json")).read_bytes())
    for group, old in baseline["groups"].items():
        now = result["groups"][group]
        for name, d in old["methods"].items():
            require(d == now["methods"][name], "development scores changed")
    result["paired"] = compare(engine, records)
    return result, records


if __name__ == "__main__":
    if len(sys.argv) < 2 or sys.argv[1] not in ("queue", "heat"):
        raise SystemExit("supply queue or heat")
    output(*measure(sys.argv[1]), sys.argv[2:])
