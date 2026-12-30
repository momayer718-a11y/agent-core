"""Temporary vacancies and local histories. Enumeration uses no outcome-driven filtering."""

import argparse
import json
from collections import Counter
from hashlib import sha256
from itertools import product
from pathlib import Path

from earlier import compare, memory_at, metrics, process

SIZES = {"dev": 3, "hold": 9}
MODES = ("stay", "gone", "one", "two", "three", "apart")
RULES = ("keep", "now", 1, 2, 3)
HERE = Path(__file__).resolve().parent


def choose(memory, rule):
    if not memory or rule == "now":
        return 0
    fastest = memory[0][2]
    cadence = memory[1][0] if len(memory) > 1 else 0
    elapsed = hits = 0
    for j, (gap, w, lag) in enumerate(memory):
        elapsed += gap or 0
        fastest = min(fastest, lag)
        if lag > 2 * fastest:
            hits = 0
            planned = fastest
        elif rule != "keep" and w and elapsed < j * cadence:
            hits = hits + 1 if lag == fastest else 0
            planned = 0 if hits >= rule else w
        else:
            planned = w
    return planned


def play(stream, rule):
    rows = []
    hist = []
    for a, b in stream:
        w = choose(hist, rule)
        pair = process((a, b), (w, 0), 1)
        assert not rows or max(x[4] for x in rows[-1]) <= min(a, b)
        hist.append((a - rows[-1][0][0] if rows else None, w, pair[0][4] - pair[0][2]))
        rows.append(pair)
    return rows


def grids(n, mode):
    for bits in product((0, 1), repeat=n):
        for j in [0] if mode in ("stay", "gone") else range(n):
            offsets = {
                "stay": [],
                "gone": range(n + 1),
                "one": [0],
                "two": [0, 1],
                "three": [0, 1, 2],
                "apart": [0, 2],
            }[mode]
            switches = [
                (i < n or mode == "gone") and i - j in offsets for i in range(n + 1)
            ]
            early = [0] * 12 + list(bits) + [0]
            away = [True] * 6 + [False] * 6 + switches
            yield (
                bits,
                j,
                [
                    (12 * (i + 1) - e, 12 * (i + 1) + 5 * away[i])
                    for i, e in enumerate(early)
                ],
            )


def branch_test(bits, j, data, old):
    # Same own history including the current arrival, differing future service contention.
    i = 13 + j
    if not bits[j] or (j + 1 < len(bits) and bits[j + 1]):
        return
    permanent = [
        (a, 12 * (k + 1) + 5 if k >= 12 else b) for k, (a, b) in enumerate(data)
    ]
    other = play(permanent, "keep")
    if [x[0] for x in old[:i]] != [x[0] for x in other[:i]]:
        return
    assert old[i][0][0] == other[i][0][0]

    def costs(row):
        return [tuple(z[4] - z[0] for z in process(row, (w, 0), 1)) for w in (0, 2)]

    x, y = costs(data[i]), costs(permanent[i])
    if (
        x[0][0] > x[1][0]
        and x[0][1] > x[1][1]
        and y[0][0] < y[1][0]
        and y[0][1] <= y[1][1]
    ):
        return dict(
            arrival=data[i][0],
            ordinary=old[i - 1][0],
            temporary=x,
            permanent=y,
            early=bits,
            at=j + 1,
        )


def summarize(n, mode):
    tab = {str(k): Counter() for k in RULES}
    digest = sha256()
    proof = 0
    examples = {}
    for bits, j, data in grids(n, mode):
        old = play(data, "keep")
        direct = play(data, "now")
        prefix = compare(direct[8:12], old[8:12])
        assert prefix["joint"] and all(row[0][1] == 2 for row in old[8:12])
        if mode == "one":
            match = branch_test(bits, j, data, old)
            if match:
                examples.setdefault("ambiguous", match)
                proof += 1
        for rule in RULES:
            log = (
                old if rule == "keep" else direct if rule == "now" else play(data, rule)
            )
            digest.update(json.dumps(log, separators=(",", ":")).encode())
            stat = tab[str(rule)]
            left = next(
                (
                    t
                    for t in range(12, len(log))
                    if log[t - 1][0][1] and not log[t][0][1]
                ),
                None,
            )
            withdraw = left is not None
            delta = compare(old, log)
            lost = delta["a_slower"] + delta["b_slower"] > 0
            clean = (
                withdraw
                and not lost
                and delta["a_saved_time"] > 0
                and not delta["harmed"]
            )
            stat.update(delta)
            stat.update(
                early=int(any(bits)),
                withdraw=int(withdraw),
                lost=int(lost),
                clean=int(clean),
                missed=int(any(bits) and not withdraw),
                dependent=0,
            )
            if withdraw:
                assert log[:left] == old[:left]
                if mode == "gone":
                    trace = memory_at(log, left - 1)
                    gap, w, d = trace[-1]
                    assert d == 2 and w and choose(trace, rule) == 0
                    assert choose(trace[:-1] + [(gap, w, d + 1)], rule) == w
                    stat["dependent"] += 1
                if lost:
                    examples.setdefault(
                        str(rule),
                        dict(
                            early=bits,
                            at=j + 1,
                            quit=left - 11,
                            before=old[left - 1 : left + 1],
                            after=log[left - 1 : left + 1],
                            baseline=metrics(old),
                            actual=metrics(log),
                        ),
                    )
    return dict(
        totals=tab, ambiguous=proof, examples=examples, digest=digest.hexdigest()
    )


def collect(sample):
    n = SIZES[sample]
    trials = {k: summarize(n, k) for k in MODES}

    def score(mode, k, f):
        return trials[mode]["totals"][str(k)][f]

    tests = {
        "stay": all(not score("stay", k, "withdraw") for k in (1, 2, 3)),
        "all_early": score("gone", 1, "clean") == 2**n - 1,
        "conflict": trials["one"]["ambiguous"] > 0,
    }
    for k in (1, 2, 3):
        tests[f"coverage{k}"] = 2 * score("gone", k, "clean") >= 2**n
        tests[f"evidence{k}"] = score("gone", k, "clean") == score(
            "gone", k, "dependent"
        )
        for mode, limit in zip(MODES[2:], (1, 2, 3, 2), strict=True):
            tests[mode + str(k)] = (score(mode, k, "lost") > 0) == (limit >= k)
    return dict(n=n, tests=tests, trials=trials, passed=all(tests.values()))


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Enable assertions")
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("sample", choices=SIZES)
    p.add_argument("--check", action="store_true")
    args = p.parse_args()
    out = collect(args.sample)
    if args.check:
        assert json.loads(json.dumps(out)) == json.loads(
            (HERE / f"absence_{args.sample}.json").read_bytes()
        )
        print("All vacancy episodes, matches and goals agree.")
    else:
        print(json.dumps(out, sort_keys=True, indent=2))
