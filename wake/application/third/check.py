"""Compare forward and backward audits with explicit zero counts."""
import json
from audit import observed
from oracle import METHODS, grade, load, same


def verify(group, rows):
    totals, details = grade(group, rows)
    for r in rows:
        key = r["seed"], r["case"], r["method"]
        same(observed(r), details[key], (key, "per-run measurements"))
    return totals


def combine(left, right):
    both = {}
    for m in METHODS:
        same(sorted(left[m]), sorted(right[m]), "counter schema")
        both[m] = {key: left[m][key] + right[m][key] for key in left[m]}
    return both


if __name__ == "__main__":
    groups = {}
    for g in ("dev", "hold", "edge"):
        rows = load(g)
        groups[g] = verify(g, rows)
        print(g, len(rows), "rows agree, including zero counts")
    print(json.dumps(combine(groups["dev"], groups["hold"]), sort_keys=True))
