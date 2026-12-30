"""Rebuild each day using signed contact counts and a discrete service queue."""

import json
import random
import sys
from collections import Counter
from functools import lru_cache
from hashlib import sha256
from pathlib import Path

from columns_check import enqueue, priced

ALL = [divmod(i, 8) for i in range(64)]
ORDER = "local habit direct common private wrong flat offset".split()


@lru_cache(maxsize=None)
def queue(length, w):
    return enqueue(length, w, 8)


def play(jobs, duration, how, skip=None):
    scores = [0] * 17
    log = []
    marks = []

    def s(i, j):
        return scores[-1] + scores[i] + scores[8 + j]

    for h, (i, j) in enumerate(jobs):
        if how in ("flat", "direct"):
            w = 0
        elif how == "habit" and h > 7:
            w = 2
        else:
            w = 2 if s(i, j) >= 1 else 0
        t = duration[i, j]
        log.append(queue(t, w))
        if t + w == 8 and h != skip:
            increment = 1 - w
            if how != "private":
                scores[-1] += increment
            if how != "common":
                scores[(i + (how == "wrong")) % 8] += increment
                scores[8 + (j + (how == "wrong")) % 8] += increment
        if how == "local" and h >= 8 and (h - 7) % 64 == 0:
            marks.append(sum(duration[p] + 2 * (s(*p) > 0) == 8 for p in ALL))
    return log, marks


def check(path):
    doc = json.loads(Path(path).read_text())
    lo, hi = doc["first"], doc["last"]
    assert (lo, hi) in {(2401, 2412), (84001, 84512)} and len(
        doc["hashes"]
    ) == hi - lo + 1
    rounds = [Counter() for _ in range(9)]
    costs = {m: Counter() for m in ORDER}
    counts = Counter()
    cases = {}
    peak = 0
    for seed in range(lo, hi + 1):
        g = random.Random(seed)
        l, r = [g.sample(range(8), 4) for _ in range(2)]
        durations = {(a, b): 4 + 2 * (a in l) + 2 * (b in r) for a, b in ALL}
        jobs = [(l[g.randrange(4)], r[g.randrange(4)]) for _ in range(8)]
        for _ in range(8):
            block = ALL[:]
            g.shuffle(block)
            jobs += block
        trial, tail = play(jobs, durations, "local")
        raw = {}
        for rule in ORDER[:-1]:
            raw[rule] = play(jobs, durations, rule)[0] if rule != "local" else trial
        raw["offset"] = trial[:8] + [
            queue(durations[jobs[t]], trial[t - 1 if (t - 8) % 64 else t + 63][1])
            for t in range(8, 520)
        ]
        assert (
            doc["hashes"][seed - lo]
            == sha256(b"".join(bytes(r) for m in ORDER for r in raw[m])).hexdigest()
        )
        base = raw["habit"]
        for m, arr in raw.items():
            costs[m].update(priced(base, arr))
            costs[m]["blocked"] += sum(row[2] == 8 for row in arr)
            costs[m]["joint_items"] += sum(
                a[4] < b[4] and a[7] < b[7] for a, b in zip(arr, base)
            )
        for h in range(9):
            stop = 8 + 64 * h
            start = max(0, stop - 64)
            window = trial[start:stop]
            rounds[h].update(priced(base[start:stop], window))
            rounds[h]["blocked"] += sum(x[2] == 8 for x in window)
            if h:
                rounds[h]["terminal"] += tail[h - 1]
        c = Counter(days=1)
        seen = set()
        wins = []
        old = []
        spent = []
        fresh = []
        for t, a in enumerate(trial):
            wins.append(a[4] < base[t][4] and a[7] < base[t][7])
            old.append(a[2] == 10)
            if a[2] == 8:
                spent.append(t)
            if wins[-1] and jobs[t] not in seen:
                fresh.append(t)
            seen.add(jobs[t])
        assert spent[0] == 0 and not any(i in spent for i in range(1, 8))
        single = [i for i in range(8, 519) if old[i - 1] and old[i + 1] and wins[i]]
        repeat = []
        for i in single:
            if jobs[i] in jobs[i + 1 :]:
                k = jobs.index(jobs[i], i + 1)
                if wins[k]:
                    repeat.append((i, k))
        c.update(
            fresh=len(fresh),
            fresh_days=int(bool(fresh)),
            isolated=len(single),
            isolated_repeat=len(repeat),
            repeat_days=int(bool(repeat)),
            presses=len(spent),
            unresolved=tail[-1],
            habit=int(all(old[4:8])),
            steady=int(spent[-1] < 456 and tail[-1] == 0),
        )
        c["passed"] = int(
            bool(
                c["habit"]
                and repeat
                and fresh
                and c["steady"]
                and priced(base, trial)["joint"]
            )
        )

        def keep(tag, **data):
            cases.setdefault(tag, dict(seed=seed, slow=[l, r], **data))

        if repeat:
            i, k = repeat[0]
            keep(
                "repeat",
                at=i + 1,
                rows=trial[i - 1 : i + 2],
                next=k + 1,
                pair=list(jobs[i]),
            )
        if fresh:
            i = fresh[0]
            weights = [[0] * 17 for _ in range(2)]
            points = Counter()
            for h in spent:
                if h >= i:
                    break
                x, y = jobs[h]
                contribution = 1 + int(x == jobs[i][0]) + int(y == jobs[i][1])
                points[h] = contribution * (1 - trial[h][1])
                for u in (x, 8 + y, 16):
                    weights[trial[h][1] // 2][u] += 4
            assert sum(points.values()) <= 0 and points[0] > 0
            index = next(
                (h for h, v in points.items() if sum(points.values()) - v > 0), None
            )
            c["direct_delete"] = int(index is not None)
            alt = None
            if index is not None:
                replay = play(jobs, durations, "local", index)[0]
                alt = replay[i]
                c["replay_changes"] = sum(v != w for v, w in zip(trial, replay))
                c["replay_delete"] = int(alt[1] == 2)
            sample = dict(
                at=i + 1,
                pair=list(jobs[i]),
                row=trial[i],
                pressure=weights,
                source=None if index is None else index + 1,
                replayed=alt,
            )
            keep("new", **sample)
            if alt and alt[1]:
                keep("deletion", **sample)
        if not c["passed"]:
            keep("failed", checks=dict(c), terminal=tail)
        counts.update(c)
        peak = max(peak, len(spent))
    assert costs == doc["costs"] and rounds == doc["rounds"]
    assert counts == doc["counts"] and peak == doc["peak"]
    assert cases == doc["cases"], cases
    tests = {k: costs[k]["blocked"] > counts["presses"] for k in ("common", "wrong")}
    tests["days"] = counts["passed"] >= 0.75 * counts["days"]
    tests["offset"] = (
        sum(costs["local"][s + "_total"] - costs["offset"][s + "_total"] for s in "ab")
        < 0
    )
    assert tests == doc["tests"] and doc["passed"] == all(tests.values())
    print("signed contact, pressure deletion and queue replay", lo, hi)


if __name__ == "__main__":
    if not __debug__ or len(sys.argv) < 2:
        raise SystemExit("use checks and one or more paths")
    for path in sys.argv[1:]:
        check(path)
