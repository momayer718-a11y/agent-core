"""Independent refinement of sets of physically identical records."""

import json
import sys
from collections import Counter, defaultdict
from itertools import combinations, product
from pathlib import Path

from columns_check import enqueue

ITEMS = list(product([2, 4], repeat=5))
PAIRS = list(combinations(range(5), 2))
TIMES = [tuple(v[i] + v[j] for i, j in PAIRS) for v in ITEMS]


def delta(t, b):
    x = enqueue(t, 2, b)
    y = enqueue(t, 0, b)
    return [y[4] - x[4], y[7] - x[7]]


def refinement(known, mode):
    transitions = defaultdict(Counter)
    for block in known:
        for read in TIMES:
            pieces = defaultdict(list)
            for i in block:
                t = read[i]
                label = t if mode == "both" else t == 6
                pieces[label].append(i)
            for subset in pieces.values():
                transitions[block][tuple(subset)] += 1
    return transitions


def summary(hist):
    out = Counter()
    for block, mass in hist.items():
        for times in TIMES:
            x = [times[i] for i in block]
            positive = x.count(6)
            negative = x.count(8)
            out["worlds"] += len(block) * mass
            out["groups"] += mass
            if positive and negative:
                out["minimum_errors"] += min(positive, negative) * mass
                out["ambiguous"] += mass
                out["affected"] += mass * len(block)
                out["lost_joint"] += mass * positive
                out["hurt_now"] += mass * negative
                out["other"] += mass * x.count(4)
                out["a_change"] += mass * (2 * negative - 6 * positive - 2 * x.count(4))
                out["b_change"] += mass * 2 * (negative - positive)
    return out


def check(path):
    q = json.loads(Path(path).read_text(encoding="utf8"))
    held = q["phase"] == "hold"
    sizes = [3, 4, 6, 8, 12, 16, 24, 32] if held else [0, 1, 2]
    for mode in ("old", "both"):
        hist = Counter({tuple(range(10)): 1})
        index = {}
        for n in range(max(sizes) + 1):
            if n in sizes:
                raw = summary(hist)
                assert raw == q["counts"][mode][str(n)], (mode, n, raw)
                assert raw["worlds"] == 10 * 32 ** (n + 1)
            if n == max(sizes):
                break
            index.update(refinement(hist.keys() - index.keys(), mode))
            next_hist = Counter()
            for block, weight in hist.items():
                for small, num in index[block].items():
                    next_hist[small] += weight * num
            hist = next_hist
    for t in (4, 6, 8):
        assert q["costs"][str(t)] == delta(t, 8)
        for w in (0, 2):
            r = enqueue(t, w, 8)
            assert r[4] - r[2] == (6 if t + w == 8 else 2)
    assert q["switch"] == dict(
        worlds=640,
        groups=320,
        ambiguous=160,
        minimum_errors=160,
        lost_joint=240,
        hurt_now=240,
    )
    assert [delta(t, b) for t in (4, 6, 8) for b in (6, 8)] == [
        [-6, -2],
        [-2, 0],
        [2, 2],
        [-6, -2],
        [-2, 0],
        [2, 2],
    ]
    e = q["example"]
    assert len(e["worlds"]) == 2

    def dur(v, pair):
        return sum(2 + 2 * (v >> (i - 1) & 1) for i in pair)

    for row in e["worlds"]:
        t = dur(e["next"], row["pair"])
        assert t == row["now"] and delta(t, 8) == row["delta"]
        assert row["past"] == [
            [6 if dur(x, row["pair"]) + w == 8 else 2 for w in (2, 0)]
            for x in e["history"]
        ]
    x, y = e["worlds"]
    assert x["past"] == y["past"] and x["now"] == 8 and y["now"] == 6
    if held:
        a, b = q["counts"]["both"], q["counts"]["old"]
        tests = dict(
            rare=0 < a["16"]["affected"] < a["16"]["worlds"] / 1000,
            strict=0 < a["4"]["minimum_errors"] < b["4"]["minimum_errors"],
            witness=True,
        )
        assert q["tests"] == tests and q["passed"] == all(tests.values())
    else:
        assert q["tests"] is q["passed"] is None
    print("partition replay and timing checks", q["phase"])


if __name__ == "__main__":
    if not __debug__ or len(sys.argv) < 2:
        raise SystemExit("checks enabled and paths required")
    for f in sys.argv[1:]:
        check(f)
