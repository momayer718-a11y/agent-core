"""Paths carry pressure only while waiting for the shared station."""

import argparse
import json
from collections import Counter
from hashlib import sha256
from itertools import product
from pathlib import Path
from random import Random

from columns import bill, machine

HERE = Path(__file__).resolve().parent
RANGES = {"dev": (2401, 2412), "hold": (84001, 84512)}
METHODS = ("local", "habit", "direct", "common", "private", "wrong", "flat", "offset")
ITEMS = list(product(range(8), repeat=2))


def supply(seed):
    rng = Random(seed)
    slow = [rng.sample(range(8), 4) for _ in range(2)]
    jobs = [tuple(rng.choice(p) for p in slow) for _ in range(8)]
    for _ in range(8):
        day = ITEMS.copy()
        rng.shuffle(day)
        jobs.extend(day)
    return slow, jobs


def prep(slow, ij):
    return 4 + 2 * sum(i in p for i, p in zip(ij, slow, strict=True))


def path(press, job):
    i, j = job
    return 2 * int(
        press[0][16] + press[0][i] + press[0][j + 8]
        > 2 + press[1][16] + press[1][i] + press[1][j + 8]
    )


def load(press, job, w, time, rule):
    i, j = job
    row = press[w // 2]
    if rule != "private":
        row[16] += time
    if rule != "common":
        shift = int(rule == "wrong")
        row[(i + shift) % 8] += time
        row[8 + (j + shift) % 8] += time


def play(slow, jobs, rule="local", forced=None, drop=-1):
    press = [[0] * 17 for _ in range(2)]
    events = []
    tail = []
    writes = []
    for k, job in enumerate(jobs):
        if forced is not None:
            w = forced[k]
        elif rule in ("flat", "direct"):
            w = 0
        elif rule == "habit" and k >= 8:
            w = 2
        else:
            w = path(press, job)
        r = machine(prep(slow, job), w, 8)
        events.append(r)
        if k != drop and r[3] > r[2] and rule not in ("flat", "direct", "offset"):
            delta = r[3] - r[2]
            load(press, job, w, delta, rule)
            writes.append((k, job, w, delta))
        if k == 7:
            warm = [v.copy() for v in press]
        if rule == "local" and k >= 8 and (k - 7) % 64 == 0:
            tail.append(sum(prep(slow, x) + path(press, x) == 8 for x in ITEMS))
    return events, writes, warm, press, tail


def analyse(slow, jobs, record, habit, direct):
    events, writes, warm, end, tail = record
    aligned = [r[0] == 8 and r[1] == 2 for r in events]
    joint = [r[0] == 6 and not r[1] for r in events]
    c = Counter(days=1)
    seen = set(jobs[:8])
    new = []
    single = []
    for k in range(8, len(jobs)):
        if joint[k] and jobs[k] not in seen and path(warm, jobs[k]) == 2:
            new.append(k)
        seen.add(jobs[k])
        if joint[k] and aligned[k - 1] and k + 1 < len(events) and aligned[k + 1]:
            single.append(k)
    again = [
        (k, l)
        for k in single
        if (
            l := next(
                (u for u in range(k + 1, len(events)) if jobs[u] == jobs[k]), None
            )
        )
        is not None
        and joint[l]
    ]
    details = {}
    c["isolated"] = len(single)
    c["isolated_repeat"] = len(again)
    c["repeat_days"] = int(bool(again))
    c["fresh"] = len(new)
    c["fresh_days"] = int(bool(new))
    if again:
        k, l = again[0]
        details["repeat"] = {
            "at": k + 1,
            "rows": events[k - 1 : k + 2],
            "next": l + 1,
            "pair": jobs[k],
        }
    if new:
        k = new[0]
        before = [p.copy() for p in warm]
        effects = []
        for index in range(8, k):
            r = events[index]
            if r[3] > r[2]:
                load(before, jobs[index], r[1], r[3] - r[2], "local")
        assert not path(before, jobs[k])
        for h, p, w, t in writes:
            if h >= k:
                break
            tmp = [q.copy() for q in before]
            load(tmp, p, w, -t, "local")
            if path(tmp, jobs[k]):
                effects.append(h)
        c["direct_delete"] = int(bool(effects))
        ref = None
        if effects:
            source = effects[0]
            replay = play(slow, jobs, "delete", drop=source)[0]
            ref = source + 1
            c["replay_delete"] = int(replay[k][1] == 2)
            c["replay_changes"] = sum(
                left[1] != right[1] for left, right in zip(events, replay, strict=True)
            )
        details["new"] = {
            "at": k + 1,
            "pair": jobs[k],
            "row": events[k],
            "source": ref,
            "pressure": before,
            "replayed": None if ref is None else replay[k],
        }
        if ref is not None and replay[k][1] == 2:
            details["deletion"] = details["new"]
    first = all(
        r[1] == 2 and r[4] < v[4] and r[7] < v[7]
        for r, v in zip(events[4:8], direct[4:8], strict=True)
    )
    steady = not tail[-1] and all(r[2] == r[3] for r in events[-64:])
    assert all(
        t or not any(r[2] != r[3] for r in events[8 + 64 * i : 8 + 64 * (i + 1)])
        for i, t in enumerate(tail[:-1], 1)
    )
    assert all(prep(slow, x) + path(end, x) != 8 for x in ITEMS) or tail[-1]
    c["habit"] = int(first)
    c["steady"] = int(steady)
    c["passed"] = int(
        bool(first and again and new and steady and bill(habit, events)["joint"])
    )
    c["presses"] = len(writes)
    c["unresolved"] = tail[-1]
    return c, tail, details


def collect(phase):
    lo, hi = RANGES[phase]
    counts = Counter()
    costs = {m: Counter() for m in METHODS}
    rounds = [Counter() for _ in range(9)]
    hashes = []
    cases = {}
    peak = 0
    for seed in range(lo, hi + 1):
        slow, items = supply(seed)
        track = play(slow, items)
        runs = {"local": track[0]}
        for m in METHODS[1:-1]:
            runs[m] = play(slow, items, m)[0]
        w = [r[1] for r in runs["local"]]
        act = w[:8]
        for k in range(8, len(w), 64):
            act.extend([w[k + 63]] + w[k : k + 63])
        runs["offset"] = play(slow, items, "offset", forced=act)[0]
        b = runs["habit"]
        c, tail, details = analyse(slow, items, track, b, runs["direct"])
        peak = max(c["presses"], peak)
        counts.update(c)
        if not c["passed"]:
            details["failed"] = {"checks": dict(c), "terminal": tail}
        for tag, row in details.items():
            cases.setdefault(tag, dict(seed=seed, slow=slow, **row))
        for m, rows in runs.items():
            costs[m].update(bill(b, rows))
            costs[m]["blocked"] += sum(r[3] > r[2] for r in rows)
            costs[m]["joint_items"] += sum(r[0] == 6 and not r[1] for r in rows)
        ends = [0, 8] + [8 + 64 * i for i in range(1, 9)]
        for i, (x, y) in enumerate(zip(ends, ends[1:])):
            window = runs["local"][x:y]
            rounds[i].update(bill(b[x:y], window))
            rounds[i]["blocked"] += sum(r[2] != r[3] for r in window)
            if i:
                rounds[i]["terminal"] += tail[i - 1]
        hashes.append(
            sha256(bytes(z for m in METHODS for r in runs[m] for z in r)).hexdigest()
        )

    def saved(m):
        return sum(costs[m][s + "_saved_total"] for s in "ab")

    tests = {
        "days": counts["passed"] * 4 >= 3 * counts["days"],
        "offset": saved("local") > saved("offset"),
    }
    tests.update(
        {
            m: costs["local"]["blocked"] < costs[m]["blocked"]
            for m in ("common", "wrong")
        }
    )
    return dict(
        first=lo,
        last=hi,
        counts=counts,
        costs=costs,
        rounds=rounds,
        peak=peak,
        cases=cases,
        hashes=hashes,
        tests=tests,
        passed=all(tests.values()),
    )


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("enable checks")
    p = argparse.ArgumentParser()
    p.add_argument("phase", choices=RANGES)
    p.add_argument("--check", action="store_true")
    a = p.parse_args()
    result = collect(a.phase)
    if a.check:
        assert json.loads(json.dumps(result)) == json.loads(
            (HERE / f"pressure_{a.phase}.json").read_text(encoding="utf8")
        )
        print("pressure", a.phase, "replayed")
    else:
        print(json.dumps(result, indent=2, sort_keys=True))
