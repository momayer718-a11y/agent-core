"""Count indistinguishable histories exactly by inversion on subsets of wirings."""

import argparse
import json
from collections import Counter
from pathlib import Path

from columns import PAIRS, machine

HERE = Path(__file__).resolve().parent
SIZES = {"dev": [0, 1, 2], "hold": [3, 4, 6, 8, 12, 16, 24, 32]}
MODES = ("old", "both")
ALL = range(len(PAIRS))


def duration(i, u):
    return 4 + sum(2 * ((u >> p) & 1) for p in PAIRS[i])


def read(ready, other, w):
    r = machine(ready, w, other)
    return r[4] - r[2]


def moves(ready, other):
    a, b = [machine(ready, w, other) for w in (0, 2)]
    return a[4] - b[4], a[7] - b[7]


def census(mode, ns):
    # Intersecting compatible columns partitions the ten possible wirings.
    waits = (2,) if mode == "old" else (2, 0)
    classes = []
    for u in range(32):
        groups = {}
        for i in ALL:
            signature = tuple(read(duration(i, u), 8, w) for w in waits)
            groups[signature] = groups.get(signature, 0) | (1 << i)
        classes.append(tuple(groups.values()))
    vals = [[] for _ in range(1 << 10)]
    for mask in range(1, 1 << 10):
        ways = sum(any(k & mask == mask for k in g) for g in classes)
        vals[mask] = [ways**n for n in ns]
    for i in ALL:
        for mask in range(1, 1 << 10):
            if not mask >> i & 1:
                vals[mask] = [
                    x - y for x, y in zip(vals[mask], vals[mask | 1 << i], strict=True)
                ]
    out = [Counter() for n in ns]
    for mask, numbers in enumerate(vals):
        if not any(numbers):
            continue
        members = [i for i in ALL if mask >> i & 1]
        for u in range(32):
            state = Counter(duration(i, u) for i in members)
            for row, count in zip(out, numbers, strict=True):
                if not count:
                    continue
                assert count > 0
                row["groups"] += count
                row["worlds"] += count * len(members)
                row["minimum_errors"] += count * min(state[6], state[8])
                if state[6] and state[8]:
                    row["ambiguous"] += count
                    row["affected"] += count * len(members)
                    row["lost_joint"] += count * state[6]
                    row["hurt_now"] += count * state[8]
                    row["other"] += count * state[4]
                    for side, index in (("a", 0), ("b", 1)):
                        row[side + "_change"] += count * sum(
                            moves(t, 8)[index] * m for t, m in state.items()
                        )
    return {str(n): s for n, s in zip(ns, out, strict=True)}


def changing():
    out = Counter()
    for i in ALL:
        for u in range(32):
            t = duration(i, u)
            both = [moves(t, b) for b in (6, 8)]
            good = sum(max(d) < 0 for d in both)
            bad = sum(min(d) > 0 for d in both)
            out["worlds"] += 2
            out["groups"] += 1
            out["ambiguous"] += int(good and bad)
            out["minimum_errors"] += min(good, bad)
            out["lost_joint"] += good
            out["hurt_now"] += bad
    return out


def example():
    # Same three varying histories, including the two possible times on both actions.
    history = [1, 6, 25]
    worlds = []
    for i in (0, 1):
        worlds.append(
            dict(
                pair=[p + 1 for p in PAIRS[i]],
                past=[[read(duration(i, x), 8, w) for w in (2, 0)] for x in history],
                now=duration(i, 3),
                delta=list(moves(duration(i, 3), 8)),
            )
        )
    return dict(history=history, next=3, worlds=worlds)


def collect(phase):
    data = {mode: census(mode, SIZES[phase]) for mode in MODES}
    example_pair = example()
    u, v = example_pair["worlds"]
    assert u["past"] == v["past"] and max(v["delta"]) < 0 < min(u["delta"])
    checks = None
    if phase == "hold":
        s = data["both"]["16"]
        checks = {
            "strict": 0
            < data["both"]["4"]["minimum_errors"]
            < data["old"]["4"]["minimum_errors"],
            "rare": 0 < 1000 * s["affected"] < s["worlds"],
            "witness": True,
        }
    return {
        "phase": phase,
        "counts": data,
        "switch": changing(),
        "costs": {str(t): list(moves(t, 8)) for t in (4, 6, 8)},
        "example": example_pair,
        "tests": checks,
        "passed": None if checks is None else all(checks.values()),
    }


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("enable assertions")
    p = argparse.ArgumentParser()
    p.add_argument("phase", choices=SIZES)
    p.add_argument("--check", action="store_true")
    a = p.parse_args()
    result = collect(a.phase)
    if a.check:
        assert result == json.loads(
            (HERE / f"limit_{a.phase}.json").read_text(encoding="utf8")
        )
        print("limit", a.phase, "replayed")
    else:
        print(json.dumps(result, indent=2, sort_keys=True))
