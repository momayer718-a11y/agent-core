"""Step an independent preparation and service clock and count the full timing band."""

import json
import sys
from collections import Counter
from functools import lru_cache
from hashlib import sha256
from itertools import product
from pathlib import Path


@lru_cache(None)
def queue(b, offset, cut, delay, late):
    arrival = [-offset, late * (2 * b + 1)]
    first = [arrival[0] + delay, arrival[1]]
    work = [b - cut, b]
    start = [None, None]
    end = [None, None]
    t = min(first)
    while work[0] + work[1]:
        if t == first[0] == first[1]:
            t += b
        available = [job for job in (1, 0) if t >= first[job] and work[job] > 0]
        if available:
            item = min(available, key=first.__getitem__)
            if start[item] is None:
                start[item] = t
            work[item] -= 1
            end[item] = t + 1
        t += 1
    return tuple(
        (arrival[j], delay * (1 - j), first[j], start[j], end[j]) for j in range(2)
    )


def replay(b, p, d, c, k, r, variant):
    latched = False
    prior = None
    sequence = []
    for j in range(1, 17):
        now = p * j
        touched = j == k or (variant >= 7 and j == k + 1)
        late = (
            j <= 3 or j >= 9 and variant in (1, 4, 7, 8) or variant in (2, 5) and j == k
        )
        arrived = now - d * touched
        dry_for = r if prior is None else arrived - prior
        latched |= dry_for < r
        if variant == 6:
            build = 0
        elif variant in (3, 4, 5, 8):
            build = int(latched) * b
        else:
            build = b * int(dry_for < r)
        u, v = queue(b, d * touched, c * touched, build, late)
        line = [
            [t + now, wait, s + now, x + now, f + now] for t, wait, s, x, f in (u, v)
        ]
        sequence.append(line)
        prior = line[0][-1]
    return sequence


def book(before, actual, b):
    bill = Counter(days=1)
    for j, side in enumerate("ab"):
        old, new = ([v[j][4] - v[j][0] for v in run] for run in (before, actual))
        bill[side + "_slower"] = len(
            [m for m, (x, y) in enumerate(zip(old, new, strict=True)) if x < y]
        )
        for col, fun in [
            ("total", sum),
            ("worst", max),
            ("late", lambda it: len([t for t in it if t >= 2 * b + 1])),
        ]:
            bill[side + "_" + col] += fun(new)
            bill[side + "_saved_" + col] += fun(old) - fun(new)
    bill["loss"] = int(bool(bill["a_slower"] or bill["b_slower"]))
    end = lambda runs: max(v[4] for v in runs[-1])
    bill["end_change"] = end(actual) - end(before)
    bill["later_end"] = int(end(actual) > end(before))
    return bill


def check(src):
    obj = json.loads(Path(src).read_bytes())
    dev = obj["sample"] == "dev"
    h = sha256()
    ledger = {k: Counter() for k in ("stay", "gone", "temporary", "twice")}
    terms = Counter()
    for b in (2, 3) if dev else (4, 5, 6):
        for p in (4 * b + 1,) if dev else (4 * b + 1, 5 * b + 2):
            for d, c in product(range(1, b), range(b)):
                profile = Counter()
                for k in range(9, 11 if dev else 15):
                    for r in range(p + 1):
                        runs = [replay(b, p, d, c, k, r, z) for z in range(9)]
                        h.update(json.dumps(runs, separators=(",", ":")).encode())
                        terms["count"] += 1
                        regular, shifted, brief = runs[:3]
                        delay = lambda rows, n: rows[n - 1][0][1]
                        if any(delay(regular, i) for i in (1, 2, 3, 4)) or not all(
                            delay(regular, i) for i in range(5, 9)
                        ):
                            status = "no_habit"
                        elif regular != runs[3]:
                            status = "released_in_stay"
                        elif delay(shifted, k + 1):
                            status = "not_reused"
                        else:
                            status = "passed"
                        profile[status] += 1
                        terms[status] += 1
                        expected = r in range(
                            p - 2 * b + c + 1, p - 2 * b + c + min(d, b - c) + 1
                        )
                        assert expected == (status == "passed")
                        if not expected:
                            continue
                        terms["interior"] += (
                            p - 2 * b + c + 1 < r < p - 2 * b + c + min(d, b - c)
                        )
                        terms["early_only"] += c == 0
                        terms["paid_exact"] += (
                            not c
                            and regular[k - 1][0][-1] - regular[k - 1][0][0]
                            == 2 * b + d
                        )
                        terms["arrival_hurt"] += (
                            regular[k - 1][0][-1] - regular[k - 1][0][0] > 2 * b - c
                        )
                        terms["combined_free"] += (
                            max(
                                run[k - 1][0][-1] - run[k - 1][0][0] for run in runs[:2]
                            )
                            <= 2 * b
                        )
                        terms["expected_free"] += d <= c
                        terms["next_harm"] += brief[k][1][-1] > runs[5][k][1][-1]
                        terms["twice_reuse"] += delay(runs[7], k + 1) == 0
                        terms["twice_after"] += delay(runs[7], k + 2) == 0
                        for key, (left, right) in zip(
                            ledger, [(3, 0), (4, 1), (5, 2), (8, 7)], strict=True
                        ):
                            ledger[key].update(book(runs[left], runs[right], b))
                assert profile == obj["by_settings"][f"{b}.{p}.{d}.{c}"]
    assert h.hexdigest() == obj["digest"] and ledger == obj["costs"]
    assert Counter(obj["counts"]) == terms
    assert obj["passed"] == (0 < terms["interior"] * 2 < terms["passed"])
    print(
        obj["sample"],
        terms["count"],
        terms["passed"],
        terms["interior"],
        "full timing band checked",
    )


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Enable assertions")
    for f in sys.argv[1:]:
        check(f)
