"""Independent enumeration using signed coordinate projections and a fresh reader."""

import csv
from io import StringIO
from itertools import combinations, permutations, product
import json
from pathlib import Path
import subprocess
import sys

from envelope import bounds, breaches


def csv_text(rows):
    text = StringIO()
    csv.writer(text, lineterminator="\n").writerows(rows)
    return text.getvalue()


def census():
    result = [["channels", "length", "histories", "readings", "inside", "pair_only",
               "individual_only", "both"]]
    for n in (1, 2, 3):
        names = ("b7", "0", "Z")[:n]
        axes = sorted(key for width in (1, 2) for key in combinations(sorted(names), width))
        vectors = [[int(c == key[0]) - int(c in key[1:]) for c in names] for key in axes]
        inputs = list(product((-1, 0, 1), repeat=n))
        rows = [dict(zip(names, v)) for v in inputs]
        projections = [[sum(i * j for i, j in zip(v, direction)) for direction in vectors]
                       for v in inputs]
        for length in (1, 2, 3):
            totals = [0, 0, 0, 0]
            histories = 0
            for indices in product(range(len(rows)), repeat=length):
                prior = [rows[i] for i in indices]
                samples = [projections[i] for i in indices]
                # Sort columns independently of the online extrema scan.
                columns = [sorted(col) for col in zip(*samples)]
                want = [dict(channels=list(key), low=col[0], high=col[-1])
                        for key, col in zip(axes, columns)]
                got = bounds(prior)
                if got != want:
                    raise ArithmeticError("projection profile differs")
                histories += 1
                for current, values in zip(rows, projections):
                    out = [list(key) for key, col, value in zip(axes, columns, values)
                           if value < col[0] or value > col[-1]]
                    if breaches(got, current) != out:
                        raise ArithmeticError("projection test differs")
                    flags = {len(key) for key in out}
                    totals[(2 if 1 in flags else 0) + (1 if 2 in flags else 0)] += 1
            if histories != 3 ** (n * length) or sum(totals) != histories * 3**n:
                raise ArithmeticError("lost input")
            result.append([n, length, histories, sum(totals), *totals])
    return csv_text(result)


CONSUMER = """
from pathlib import Path
import json, sys
sys.path.insert(0, sys.argv[1])
from envelope import breaches
batch = json.load(sys.stdin)
out = []
for profile, row in batch:
    try:
        out.append(breaches(profile, row))
    except ValueError:
        out.append("invalid")
print(json.dumps(out))
"""


def reopen():
    prior = [{"b": 7, "a": -2, "c": 3}, {"b": 9, "a": 0, "c": 3}]
    profile = bounds(prior)
    current = {"a": -2, "b": 9, "c": 3}
    if [row["channels"] for row in profile] != [
        ["a"], ["a", "b"], ["a", "c"], ["b"], ["b", "c"], ["c"]
    ]:
        raise ArithmeticError("unexpected order")
    cases = [("permutation", list(p), current, [["a", "b"]] if list(p) == profile else "invalid")
             for p in permutations(profile)]
    for i, item in enumerate(profile):
        cases.append(("missing", profile[:i] + profile[i + 1:], current, "invalid"))
        for j, other in enumerate(profile):
            if i != j:
                copy = profile.copy()
                copy[i] = other
                cases.append(("duplicate", copy, current, "invalid"))
        for field, bad in (("high", True), ("low", False), ("high", item["low"] - 1),
                           ("extra", None), ("channels", [])):
            copy = profile.copy()
            copy[i] = {**item, field: bad}
            cases.append(("bad_field", copy, current, "invalid"))
    cases += [("boundary", profile, row, []) for row in prior]
    request = json.dumps([[p, row] for _, p, row, _ in cases])
    baseline = [value for _, _, _, value in cases]
    for _ in range(2):
        child = subprocess.run(
            [sys.executable, "-I", "-B", "-S", "-c", CONSUMER, str(Path(__file__).resolve().parent)],
            input=request, text=True, capture_output=True, check=True
        )
        if json.loads(child.stdout) != baseline or child.stderr:
            raise ArithmeticError("reopened profile validation differs")
    report = [["case", "inputs", "valid", "rejected", "readers"]]
    for kind in sorted({name for name, *_ in cases}):
        values = [v for name, _, _, v in cases if name == kind]
        bad = values.count("invalid")
        report.append([kind, len(values), len(values) - bad, bad, 2])
    return csv_text(report)


if __name__ == "__main__":
    print(census(), end="")
    print(reopen(), end="")
