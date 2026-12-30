"""Independent nested grouping and tick-by-tick receipt replay."""

import json
import sys
from collections import Counter
from functools import lru_cache
from hashlib import sha256
from itertools import combinations
from pathlib import Path
from random import Random

from columns_check import PROJECT, SETS, can_skip, enqueue, priced


@lru_cache(maxsize=8192)
def alternatives(records):
    winners = []
    for fields in SETS:
        if winners and len(fields) > len(winners[0][0]):
            break
        by_act = {0: {}, 2: {}}
        for act, point, duration in records:
            if by_act[act].setdefault(PROJECT[point][fields], duration) != duration:
                break
        else:
            winners.append((fields, by_act))
    return winners


def act(records, x, rule):
    if rule in {"both", "rotate"}:
        if rule == "rotate":
            waits = [t for a, _, t in records if not a]
            modified = []
            i = -1
            for a, v, t in records:
                if not a:
                    t = waits[i]
                    i += 1
                modified.append((a, v, t))
            records = modified
        possible = alternatives(frozenset(records))
        for m, table in possible:
            key = PROJECT[x][m]
            if table[2].get(key) != 6 or table[0].get(key) == 6:
                return 2
        return 0 if possible else 2
    if rule in {"stop", "exact"} and any(
        a == 0 and t == 6 and (rule == "stop" or z == x) for a, z, t in records
    ):
        return 2
    return (
        0
        if can_skip(
            [(z, t) for a, z, t in records if a],
            x,
            "minimal" if rule == "minimal" else "short",
        )
        else 2
    )


def check(path):
    doc = json.loads(Path(path).read_text(encoding="utf8"))
    lo, hi = doc["first"], doc["last"]
    assert (lo, hi) in {(1301, 1312), (82001, 83024)}
    rules = "short exact both stop rotate minimal".split()
    costs = {k: Counter() for k in rules}
    counts = {k: Counter() for k in rules}
    examples = {}
    assert hi - lo + 1 == len(doc["hashes"])
    for seed in range(lo, hi + 1):
        g = Random(seed)
        cols = g.choice(list(combinations(range(5), 2)))
        day = [(4,) * 5] * 8
        for _ in range(24):
            item = tuple(2 * g.randint(1, 2) for _ in range(5))
            chosen = g.randint(-1, 4)
            day += [
                item,
                tuple(6 - v if j == chosen else v for j, v in enumerate(item)),
            ]

        def ready(x):
            return x[cols[0]] + x[cols[1]]

        base = [
            enqueue(ready(x), 0 if j <= 1 else 2, 8 if j else 16)
            for j, x in enumerate(day)
        ]
        logs = {}
        for rule in rules:
            c = counts[rule]
            log = logs[rule] = base[:2]
            past = []
            first_bad = None
            avoid = []
            for j in range(2, 56):
                x = day[j]
                w = act(past, x, rule)
                r = enqueue(ready(x), w, 8)
                if (
                    rule == "both"
                    and first_bad is not None
                    and w
                    and x not in day[:j]
                    and r[4] == 12
                    and not act(past[: first_bad - 2] + past[first_bad - 1 :], x, rule)
                ):
                    c["actual_blocks"] += 1
                    avoid.append(j)
                log.append(r)
                past.append((w, x, r[4] - r[2]))
                if rule == "both" and r[4] > base[j][4] and first_bad is None:
                    first_bad = j
                    updates = []
                    protected = False
                    for n in range(32):
                        z = tuple(4 if ch == "1" else 2 for ch in f"{n:05b}"[::-1])
                        a, b = act(past[:-1], z, rule), act(past, z, rule)
                        c["forks"] += 1
                        if x == z and a == 0:
                            c["exact_closed_harm"] += 1
                        if a == b:
                            continue
                        updates.append([n, a, b])
                        label = (
                            "same"
                            if x == z
                            else "novel"
                            if z not in day[: j + 1]
                            else "seen"
                        )
                        move = "opened" if b == 0 else "closed"
                        p, q = enqueue(ready(z), 0, 8), enqueue(ready(z), 2, 8)
                        cost = (
                            "joint"
                            if p[7] < q[7]
                            else "harm"
                            if p[4] > q[4]
                            else "extra"
                        )
                        key = f"{label}_{move}_{cost}"
                        c[key] += 1
                        protected |= key == "novel_closed_harm"
                    if protected:
                        c["novel_day"] += 1
                    examples.setdefault(
                        "failure",
                        dict(
                            at=j + 1,
                            values=list(x),
                            row=r,
                            edits=updates,
                            seed=seed,
                            serial=[i + 1 for i in cols],
                        ),
                    )
            checks = priced(base, log)
            costs[rule].update(checks)
            good = [j for j in range(8, 56) if base[j][7] > log[j][7]]
            missed = sum(log[j][7] == base[j][7] == 12 for j in range(8, 56))
            opportunities = missed + len(good)
            moves = sum(not r[1] for r in log[8:])
            c.update(
                days=1,
                opportunities=opportunities,
                missed=missed,
                joint=len(good),
                none=int(not opportunities),
                errors=checks["a_slower"],
                again=checks["a_slower"] - checks["loss"],
                first=checks["loss"],
            )
            if moves:
                c["moves"] += moves
            if avoid:
                m = avoid[0]
                future = next((j + 1 for j in good if j > m), None)
                item = dict(
                    at=m + 1,
                    values=list(day[m]),
                    source=first_bad + 1,
                    without=0,
                    with_receipt=2,
                    later=future,
                    seed=seed,
                    serial=[v + 1 for v in cols],
                )
                examples.setdefault("saved", item)
                if future:
                    c["recovered"] += 1
                    examples.setdefault("recovered", item)
        assert (
            sha256(
                json.dumps(
                    [cols, day, logs], separators=(",", ":"), sort_keys=True
                ).encode()
            ).hexdigest()
            == doc["hashes"][seed - lo]
        ), seed
    assert examples == doc["examples"]
    assert counts == doc["counts"], (counts, doc["counts"])
    assert costs == doc["costs"]
    a, b = counts["both"], counts["short"]
    tests = dict(
        repeat=b["again"] > 0 and a["again"] <= b["again"] / 2,
        gain=a["joint"] >= 0.9 * b["joint"],
        loss=a["errors"] < b["errors"],
        protection=a["novel_day"] >= a["days"] / 32,
        actual=a["recovered"] >= a["days"] / 64,
    )
    assert doc["tests"] == tests and doc["passed"] == all(tests.values())
    print("two-action tables, consequences and deletion checks", lo, hi)


if __name__ == "__main__":
    if not __debug__ or len(sys.argv) < 2:
        raise SystemExit("require checks and at least one file")
    for arg in sys.argv[1:]:
        check(arg)
