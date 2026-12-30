"""Passive availability of a single fixture. No discretionary waiting."""

import argparse
import json
from collections import Counter
from hashlib import sha256
from pathlib import Path

HERE = Path(__file__).resolve().parent
SIZES = {"dev": (2, 3), "hold": (4, 5, 6)}
RUNS = (
    ("stay", "real", 0),
    ("gone", "real", 0),
    ("once", "real", 0),
    ("stay", "held", 0),
    ("gone", "held", 0),
    ("once", "held", 0),
    ("stay", "ready", 0),
    ("gone", "real", 1),
    ("gone", "held", 1),
)


def design(sample):
    for b in SIZES[sample]:
        for period in (4 * b + 1,) if sample == "dev" else (4 * b + 1, 5 * b + 2):
            for d in range(1, b):
                for c in range(b):
                    for k in range(8, 10 if sample == "dev" else 14):
                        for rest in range(period + 1):
                            yield b, period, d, c, k, rest


def pair(a, y, b, c, extra):
    x = a + extra
    if x < y:
        first = x
        second = max(y, x + b - c)
    else:
        second = y + b * (x == y)
        first = max(x, second + b)
    # Arrival, required preparation, submission, service start, completion.
    return [[a, extra, x, first, first + b - c], [y, 0, y, second, second + b]]


def play(spec, shift, form, repeat):
    b, p, d, c, k, r = spec
    ready = 0
    old = 0
    rows = []
    for j in range(16):
        changed = j == k or (repeat and j == k + 1)
        open_slot = (
            j < 3 or (shift == "gone" and j >= 8) or (shift == "once" and j == k)
        )
        x = (j + 1) * p
        a = x - d * changed
        y = x + (2 * b + 1) * open_slot
        make = b * int(a < ready)
        if form == "held":
            make = max(old, make)
        if form == "ready":
            make = 0
        assert not rows or max(s[-1] for s in rows[-1]) <= a
        row = pair(a, y, b, c * changed, make)
        rows.append(row)
        ready = row[0][-1] + r
        old = make
    return rows


def charge(base, rows, b):
    out = Counter(days=1)
    for side, label in enumerate("ab"):
        x, y = ([r[side][-1] - r[side][0] for r in job] for job in (base, rows))
        for tag, f in (
            ("total", sum),
            ("worst", max),
            ("late", lambda v: sum(t > 2 * b for t in v)),
        ):
            out[label + "_" + tag] = f(y)
            out[label + "_saved_" + tag] = f(x) - f(y)
        out[label + "_slower"] = sum(u < v for u, v in zip(x, y, strict=True))
    end = max(x[-1] for x in rows[-1]) - max(x[-1] for x in base[-1])
    out["end_change"] = end
    out["later_end"] = int(end > 0)
    out["loss"] = int(out["a_slower"] + out["b_slower"] > 0)
    return out


def solve(spec, models):
    b, p, d, c, k, r = spec
    stay, gone, temp, old, far, once, direct, again, ref = models
    prior = charge(direct[4:8], stay[4:8], b)
    if not (
        all(not x[0][1] for x in stay[:4])
        and all(x[0][1] == b for x in stay[4:8])
        and all(
            prior[t + "_saved_total"] > 0
            and prior[t + "_saved_late"] >= 0
            and prior[t + "_saved_worst"] >= 0
            for t in "ab"
        )
    ):
        return "no_habit"
    if (
        stay[: k + 1] != old[: k + 1]
        or gone[: k + 1] != far[: k + 1]
        or [x[0] for x in stay[:k]] != [x[0] for x in gone[:k]]
    ):
        return "earlier"
    if stay[k][0][1] != b or gone[k][0][1] != b:
        return "no_preparation"
    if stay != old:
        return "released_in_stay"
    if any(line[0][1] for line in gone[k + 1 :]):
        return "not_reused"
    next_arrival = p * (k + 2)
    swapped = [b * int(z[k][0][-1] + r > next_arrival) for z in (gone, stay)]
    ordinary = [pair((k + 1) * p, m[k][1][0], b, 0, b)[0][-1] + r for m in (stay, gone)]
    if swapped != [0, b] or min(ordinary) <= next_arrival:
        return "swap_failed"
    price = charge(far, gone, b)
    if price["a_saved_total"] <= 0 or price["loss"] or price["later_end"]:
        return "cost"
    return "passed"


def impact(m, k, p, b, c):
    x = m[k]
    y = pair((k + 1) * p, x[1][0], b, c, x[0][1])
    assert x[1][4] == y[1][4]
    return x[0][-1] - x[0][0] - (y[0][-1] - y[0][0])


def collect(sample):
    h = sha256()
    total = Counter()
    cells = {}
    bills = {}
    cases = {}
    ranges = {}
    for spec in design(sample):
        b, p, d, c, k, r = spec
        runs = [play(spec, *args) for args in RUNS]
        h.update(json.dumps(runs, separators=(",", ":")).encode())
        stay, gone, temp, old, far, once, direct, again, ref = runs
        reason = solve(spec, runs)
        tag = f"{b}.{p}.{d}.{c}"
        bucket = cells.setdefault(tag, Counter())
        bucket[reason] += 1
        total["count"] += 1
        total[reason] += 1
        lower = p - 2 * b + c
        upper = min(p - b, lower + d)
        total["off_prediction"] += int((lower < r <= upper) != (reason == "passed"))
        if reason != "passed":
            continue
        ranges.setdefault((b, p, d, c, k), set()).add(r)
        for name, x, y in (
            ("stay", old, stay),
            ("gone", far, gone),
            ("temporary", once, temp),
            ("twice", ref, again),
        ):
            bills.setdefault(name, Counter()).update(charge(x, y, b))
        ordinary = [impact(m, k, p, b, 0) for m in (stay, gone)]
        fixed = [impact(m, k, p, b, c) for m in (stay, gone)]
        assert [v[0] for v in temp[: k + 1]] == [v[0] for v in gone[: k + 1]]
        now = charge([once[k + 1]], [temp[k + 1]], b)
        t = dict(
            early_only=int(not c),
            paid_exact=int(not c and ordinary == [d, 0]),
            arrival_hurt=int(max(fixed) > 0),
            combined_free=int(max(ordinary) <= 0),
            expected_free=int(c >= d),
            free_mismatch=int((c >= d) != (max(ordinary) <= 0)),
            next_harm=now["loss"],
            twice_reuse=int(again[k + 1][0][1] == 0),
            twice_after=int(again[k + 2][0][1] == 0),
        )
        total.update(t)
        for key, take in [
            ("arrival", not c),
            ("no_extra", c >= d),
            ("interior", lower + 1 < r < upper),
        ]:
            if take and key not in cases:
                cases[key] = {
                    "block": b,
                    "period": p,
                    "early": d,
                    "shorter": c,
                    "settling": r,
                    "target": k + 1,
                    "ordinary": ordinary,
                    "fixed": fixed,
                    "trace": {
                        label: m[k : k + 3]
                        for label, m in [
                            ("stay", stay),
                            ("gone", gone),
                            ("temporary", temp),
                            ("twice", again),
                        ]
                    },
                }
    robust = sum(
        (r - 1 in values and r + 1 in values)
        for values in ranges.values()
        for r in values
    )
    total["interior"] = robust
    tests = dict(
        interval=total["off_prediction"] == 0,
        price=total["paid_exact"] == total["early_only"] > 0,
        materials=total["combined_free"] > 0 and not total["free_mismatch"],
        temporary=total["next_harm"] == total["passed"],
        interior=0 < 2 * robust < total["passed"],
    )
    return dict(
        sample=sample,
        counts=total,
        by_settings=cells,
        costs=bills,
        examples=cases,
        tests=tests,
        passed=all(tests.values()),
        digest=h.hexdigest(),
    )


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Enable assertions")
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("sample", choices=SIZES)
    p.add_argument("--check", action="store_true")
    args = p.parse_args()
    result = collect(args.sample)
    if args.check:
        assert result == json.loads((HERE / f"fixture_{args.sample}.json").read_bytes())
        print("Passive availability, timing band, and sensitivity agree.")
    else:
        print(json.dumps(result, sort_keys=True, indent=2))
