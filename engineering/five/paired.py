"""Independent implementation for the second comparison, with a per-tick service queue."""

import json
import random
import sys
from collections import Counter
from hashlib import sha256
from pathlib import Path

from independent import report

ROOT = Path(__file__).resolve().parent
SCHEDULES = [
    p + "-" + k
    for p in ("fresh", "lasting")
    for k in ("aligned", "offset", "free", "start", "stop")
] + ["absent-none"]
ARMS = "now always copy mean range frozen mean0 mean1 mean2 mean3 range0 range1 range2 range3 rotate transplant erase".split()


def input_day(seed, kind, case):
    pace, mode = case.split("-")

    def choices(key, end, count=96):
        rand = random.Random(str(seed) + "/" + key)
        return [rand.randint(0, end) for _ in range(count)]

    jobs = [[], []]
    for j in range(2):
        forced = choices("prep" + str(j), 3)
        if pace == "lasting":
            for i, same in enumerate(choices("stay" + str(j), 7, 95), 1):
                if same != 0:
                    forced[i] = forced[i - 1]
        jitter = choices("shift" + str(j), 1)
        service = choices("work" + str(j), 2)
        for i, f in enumerate(forced):
            at = 12 * i
            if mode == "offset":
                at += jitter[i]
            jobs[j].append(
                (at, int(f == 0 and pace != "absent"), service[i] + 1 if kind == "dock" else 1)
            )
    penalty = [
        0
        if mode == "free" or (mode == "start" and t < 48) or (mode == "stop" and t >= 48)
        else 3
        for t in range(96)
    ]
    return list(zip(jobs[0], jobs[1], choices("tie", 1), penalty, strict=True))


def action(name, previous, party):
    if name == "always":
        return 1
    if not previous or name == "now":
        return 0
    if name == "frozen":
        previous = previous[:48]
    last = [p[party] for p in previous[-16:]]
    old = int(last[-1][2] > last[-1][0])
    if name == "copy":
        return old
    if name == "mean":
        waited = [b - a for a, _, s, _, b in last if s != a]
        instant = [b - a for a, _, s, _, b in last if s == a]
        if min(len(waited), len(instant)) < 2:
            return 0
        return int(sum(waited) / len(waited) < sum(instant) / len(instant))
    if len(last) < 4:
        return 0
    post = [done - sent for _, _, sent, _, done in last]
    if post[-1] - min(post) > max(post) - post[-1]:
        return 1 - old
    return old


def recombine(day, original, arm, seed):
    delay = [[0, 0] for _ in day]
    for side in (0, 1):
        source = random.Random(f"{seed}/reorder/{arm[-1]}/{side}")
        for start in (0, 48):
            order = [k for k in range(start, start + 48) if day[k][side][1] == 0]
            old = [original[k][side][2] - day[k][side][0] for k in order]
            if arm == "rotate":
                new = [
                    old[(index + len(order) // 2) % len(order)] for index in range(len(order))
                ]
            else:
                new = old.copy()
                source.shuffle(new)
            for k, wait in zip(order, new, strict=True):
                delay[k][side] = wait
            assert sum(new) == sum(old)
    return delay


def run(day, name, kind, original, seed, trigger):
    fixed = None
    if name[-1].isdigit() or name == "rotate":
        fixed = recombine(
            day, original["mean" if name.startswith("mean") else "range"], name, seed
        )
    hist = []
    for i, (a, b, top, fee) in enumerate(day):
        issued = []
        for s, (due, force, cost) in enumerate((a, b)):
            if force:
                duration = 1
            elif fixed is not None:
                duration = fixed[i][s]
            elif name == "erase" and i == trigger:
                duration = 0
            else:
                owner = 1 - s if name == "transplant" and i == trigger else s
                duration = action(name, hist, owner)
            issued.append(due + duration)
        line = []
        paused = 0
        began = [None, None]
        completed = [None, None]
        for now in range(min(issued), 12 * i + 12):
            if issued[0] == issued[1] == now:
                paused = fee
            for s in (top, 1 - top):
                if issued[s] == now:
                    line.append(s)
            if paused:
                paused -= 1
                continue
            for _ in range(
                (2 if kind == "dock" else 1) - sum(t is not None and now < t for t in completed)
            ):
                if line:
                    s = line.pop(0)
                    began[s] = now
                    completed[s] = now + (a, b)[s][2]
            if None not in completed and max(completed) <= now:
                break
        assert None not in completed and max(completed) <= now and not line
        hist.append(
            [
                [job[0], job[1], issued[s], began[s], completed[s]]
                for s, job in enumerate((a, b))
            ]
        )
    return hist


def assess(day, other):
    all_fields, first, effect = report(day, other)
    take = {
        k: all_fields[k]
        for k in ("days", "joint", "clean", "harmed", "saved", "slower", "held")
    }
    take["loss_days"] = all_fields["piece_loss"]
    return take, first, effect


def verify(file):
    stored = json.loads((ROOT / file).read_bytes())
    a, b = stored["first"], stored["last"]
    assert (a, b) in ((521, 528), (62001, 62320))
    assert set(stored["devices"]) == {"gate", "dock"}
    for kind, device in stored["devices"].items():
        assert set(device["conditions"]) == set(SCHEDULES)
        for condition, expected in device["conditions"].items():
            tally = {
                r: {part: Counter() for part in ("whole", "first", "second")} for r in ARMS
            }
            h = sha256()
            tests = {k: Counter() for k in ("erase", "transplant")}
            samples = {}
            for seed in range(a, b + 1):
                day = input_day(seed, kind, condition)
                tables = {}
                first = None
                for rule in ARMS:
                    rows = tables[rule] = run(day, rule, kind, tables, seed, first)
                    h.update(json.dumps(rows, separators=(",", ":")).encode())
                    for tag, ids in (
                        ("first", slice(48)),
                        ("second", slice(48, None)),
                        ("whole", slice(None)),
                    ):
                        cost, voluntary, finish = assess(tables["now"][ids], rows[ids])
                        tally[rule][tag].update(cost)
                        if rule == "range" and tag == "whole":
                            if voluntary is not None:
                                first = voluntary - 1
                            obs = {
                                "seed": seed,
                                "first_choice": voluntary,
                                "first_outcome": finish,
                                **cost,
                            }
                            for key, ok in (
                                ("first", True),
                                ("joint", cost["joint"]),
                                ("clean", cost["clean"]),
                                ("harmed", cost["harmed"]),
                                ("failed", not cost["joint"]),
                            ):
                                if ok:
                                    samples.setdefault(key, obs)
                    if rule in tests and first is not None:
                        c = tests[rule]
                        normal = tables["range"]
                        diff = [
                            x[2] != y[2]
                            for x, y in zip(rows[first], normal[first], strict=True)
                        ]
                        shifted = [
                            x[4] != y[4]
                            for x, y in zip(rows[first], normal[first], strict=True)
                        ]
                        c.update(
                            opportunities=1,
                            changed=int(any(diff)),
                            both_changed=int(all(diff)),
                            other_now=int((diff[0] and shifted[1]) or (diff[1] and shifted[0])),
                            unchanged_side_affected=int(
                                any(shifted)
                                and (
                                    (diff[0] and not diff[1] and shifted[1])
                                    or (diff[1] and not diff[0] and shifted[0])
                                )
                            ),
                            future_changed=int(rows[first + 1 :] != normal[first + 1 :]),
                        )
            assert expected["digest"] == h.hexdigest(), (kind, condition, "trace")
            assert tally == expected["counts"] and samples == expected["examples"], (
                kind,
                condition,
                "summary",
            )
            assert tests == expected["memory"]
            for key in ("mean", "range"):
                gap = tally[key]["whole"]["joint"] * 4 - sum(
                    tally[f"{key}{i}"]["whole"]["joint"] for i in range(4)
                )
                assert gap == expected["gap_x4"][key]
        main = device["conditions"]["lasting-aligned"]
        x = main["counts"]["range"]["whole"]["joint"]
        assert device["coverage"] == (x / (b - a + 1) >= 0.25)
        assert device["timing"] == (main["gap_x4"]["range"] / (4 * (b - a + 1)) > 0.1)
        assert device["rotation"] == (x > main["counts"]["rotate"]["whole"]["joint"])
        assert device["larger"] == (
            main["gap_x4"]["range"] > device["conditions"]["fresh-aligned"]["gap_x4"]["range"]
        )
        print(kind, a, b, "all 11 conditions and 17 paired arms agree", flush=True)
    assert stored["passed"] == all(
        v["timing"] and v["coverage"] for v in stored["devices"].values()
    )


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Use assertions")
    for filename in sys.argv[1:] or ("streak_dev.json", "streak_hold.json"):
        verify(filename)
