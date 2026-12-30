"""Enumerate completions independently of the pair finder. No workspace access."""

import json
import sys
from collections import Counter
from itertools import product
from pathlib import Path

# This script uses the engineering package from the main checkout.
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from corework.witness import compare

NAMES = ("x", "y", "z")
STATES = list(product("01", repeat=3))


def observed(rule, mask):
    return [
        {
            "run": f"r{i}",
            "inputs": dict(zip(NAMES, state)),
            "output": str((rule >> i) & 1),
        }
        for i, state in enumerate(STATES)
        if mask >> i & 1
    ]


def omittable(axis):
    # Construct all 16 two-input functions directly: do not search for pairs.
    result = set()
    for values in product(range(2), repeat=4):
        rule = 0
        for i, state in enumerate(STATES):
            remaining = [x for j, x in enumerate(state) if j != axis]
            rule |= values[int("".join(remaining), 2)] << i
        result.add(rule)
    return result


def counterexamples():
    hidden = [
        {"run": "a", "inputs": {"switch": "0"}, "output": "0"},
        {"run": "b", "inputs": {"switch": "1"}, "output": "1"},
    ]
    # Same data can be made by a hidden timer or a rule change.
    for i, row in enumerate(hidden):
        if row["output"] != str(i) or row["output"] != row["inputs"]["switch"]:
            raise AssertionError("bad alternative")
    both = [{**r, "inputs": {**r["inputs"], "timer": r["output"]}} for r in hidden]
    unstable = hidden + [{"run": "c", "inputs": {"switch": "0"}, "output": "1"}]
    out = {
        k: compare(v)
        for k, v in [
            ("hidden_timer", hidden),
            ("always_synchronous", both),
            ("changed_rule", unstable),
        ]
    }
    if (
        out["hidden_timer"]["pairs"] != {"switch": ["a", "b"]}
        or out["always_synchronous"]["pairs"]
        or out["changed_rule"]["pairs"]
        or not out["changed_rule"]["contradictions"]
    ):
        raise AssertionError(out)
    return out


def run():
    counts = Counter()
    counts_by_size = {i: Counter() for i in range(1, 9)}
    omit = [omittable(i) for i in range(3)]
    for mask in range(1, 256):
        for rule in range(256):
            # Compatibility is equality of truth-table entries on the visible rows.
            compatible = {f for f in range(256) if (f ^ rule) & mask == 0}
            must = {n for n, free in zip(NAMES, omit) if compatible.isdisjoint(free)}
            actual = {n for n, free in zip(NAMES, omit) if rule not in free}
            rows = observed(rule, mask)
            out = compare(rows)
            got = set(out["pairs"])
            if must != got or out["contradictions"] or not got <= actual:
                raise AssertionError((rule, mask, out, must, actual))
            for n, pair in out["pairs"].items():
                a, b = [next(row for row in rows if row["run"] == r) for r in pair]
                diff = {k for k in NAMES if a["inputs"][k] != b["inputs"][k]}
                if diff != {n} or a["output"] == b["output"]:
                    raise AssertionError((rule, mask, n, pair))
            for c in [counts, counts_by_size[len(rows)]]:
                c.update(
                    views=1,
                    witnessed=len(got),
                    required_in_truth=len(actual),
                    hidden_required=len(actual - got),
                    no_pairs=int(not got),
                    complete=int(got == actual),
                )
    if counts["views"] != 256 * 255:
        raise AssertionError(counts)
    return {
        "totals": counts,
        "by_visible_rows": counts_by_size,
        "controls": counterexamples(),
    }


if __name__ == "__main__":
    text = json.dumps(run(), ensure_ascii=False, indent=2) + "\n"
    if sys.argv[1:] == ["--check"]:
        if Path(__file__).with_name("counts.json").read_text(encoding="utf-8") != text:
            raise SystemExit("counts differ")
        print("65,280 views and all reported pairs match enumeration")
    elif len(sys.argv) == 1:
        print(text, end="")
    else:
        raise SystemExit("usage: study.py [--check]")
