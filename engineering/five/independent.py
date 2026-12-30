"""Reconstruct each service tick and all counters without importing the decision program."""

import hashlib
import json
import random
import sys
from collections import Counter, deque
from pathlib import Path

MODES = "now always copy coin local frozen shuffle exchange".split()
SITUATIONS = "aligned offset free stop start none shared".split()


def build(number, kind, condition, arm, other=None):
    def source(label):
        return random.Random(str(number) + "/" + label)

    pair = (0, 1)

    def streams(tag):
        return [source(tag + "0"), source(tag + "1")]

    order = source("tie")
    wait, effort, jitter, coin = map(streams, ("prep", "work", "shift", "coin"))
    schedule = []
    for i in range(96):
        forced = [int(roll.randint(0, 3) == 0) for roll in wait]
        if condition == "none":
            forced = [0, 0]
        if condition == "shared":
            forced[1] = forced[0]
        slow = condition not in ("free", "stop", "start")
        if condition == "stop":
            slow = i < 48
        if condition == "start":
            slow = i >= 48
        arrived = [
            12 * i + (jitter[j].randint(0, 1) if condition == "offset" else 0) for j in pair
        ]
        lengths = [1 if kind == "gate" else g.randint(1, 3) for g in effort]
        schedule.append((arrived, forced, lengths, order.randint(0, 1), slow))
    masks = [[0] * 96 for _ in pair]
    if arm in ("shuffle", "exchange"):
        for j in pair:
            rand = source(f"mix{j}")
            donor = 1 - j if arm == "exchange" else j
            for start in (0, 48):
                eligible = [p for p in range(start, start + 48) if not schedule[p][1][donor]]
                took = [other[p][donor][2] != other[p][donor][0] for p in eligible]
                if arm == "shuffle":
                    rand.shuffle(took)
                for p, t in zip(eligible, took, strict=True):
                    masks[j][p] = int(t)
    recent = [deque(maxlen=16), deque(maxlen=16)]
    record = []
    for i, (at, forced, lengths, first, slow) in enumerate(schedule):
        submit = []
        for j in pair:
            past = recent[j]
            # Compare per-group elapsed averages, using small exact sums.
            ready = [spent for dur, spent in past if not dur]
            held = [spent for dur, spent in past if dur]
            if arm in ("local", "frozen"):
                extra = (
                    len(ready) >= 2
                    and len(held) >= 2
                    and sum(held) / len(held) < sum(ready) / len(ready)
                )
            elif arm == "copy":
                extra = bool(past and past[-1][0])
            elif arm == "coin":
                extra = coin[j].randint(0, 1)
            elif arm == "always":
                extra = 1
            else:
                extra = masks[j][i]
            submit.append(at[j] + int(bool(extra or forced[j])))
        starts = [None, None]
        finish = [None, None]
        line = deque()
        blocked = 0
        # Collect simultaneous arrivals, then advance an idle or occupied facility.
        for t in range(12 * i, 12 * i + 12):
            coming = [j for j in (first, 1 - first) if submit[j] == t]
            if len(coming) == 2 and slow:
                blocked = 3
            line.extend(coming)
            if blocked:
                blocked -= 1
                continue
            open_count = (1 if kind == "gate" else 2) - sum(
                x is not None and x > t for x in finish
            )
            while line and open_count:
                j = line.popleft()
                starts[j] = t
                finish[j] = t + lengths[j]
                open_count -= 1
            if all(x is not None and x <= t for x in finish):
                break
        assert all(x is not None and x <= t for x in finish) and not line
        record.append([[at[j], forced[j], submit[j], starts[j], finish[j]] for j in pair])
        for j in pair:
            if arm != "frozen" or i <= 47:
                recent[j].append((submit[j] - at[j], finish[j] - at[j]))
    return record


def report(ref, observed):
    old, new = [], []
    for stream, store in ((ref, old), (observed, new)):
        for s in range(2):
            store.append([d[s][4] - d[s][0] for d in stream])
    changes = [b - a for a, b in zip(sum(old, []), sum(new, []), strict=True)]
    waits = [n for n, row in enumerate(observed, 1) for a, f, h, _, _ in row if h > a + f]
    effect = next(
        (
            n
            for n, (a, b) in enumerate(zip(ref, observed, strict=True), 1)
            if [x[-1] for x in a] != [x[-1] for x in b]
        ),
        None,
    )

    def stats(xs):
        return (sum(xs), max(xs), sum(v >= 5 for v in xs))

    harm = any(
        any(b > a for a, b in zip(stats(old[j]), stats(new[j]), strict=True)) for j in (0, 1)
    )
    both = not harm and all(sum(new[j]) < sum(old[j]) for j in (0, 1))
    adverse = max(changes) > 0
    fields = {
        "changed": int(bool(waits)),
        "held": len(waits),
        "harmed": int(harm),
        "days": 1,
        "joint": int(both),
        "saved": -sum(changes),
        "slower": sum(v > 0 for v in changes),
        "faster": sum(v < 0 for v in changes),
        "clean": int(both and not adverse),
        "piece_loss": int(adverse),
        "together": sum(a[2] == b[2] for a, b in observed),
        "moved_only": int(adverse and sum(changes) == 0),
        "positive_with_harm": int(harm and sum(changes) < 0),
    }
    return fields, waits[0] if waits else None, effect


def verify(file):
    data = json.loads(Path(file).read_bytes())
    left, right = data["first"], data["last"]
    assert (left, right) in ((501, 508), (61001, 61256))
    assert set(data["devices"]) == {"gate", "dock"}
    for kind, group in data["devices"].items():
        assert set(group["scenes"]) == set(SITUATIONS)
        for scene, expected in group["scenes"].items():
            tally = {r: {k: Counter() for k in ("first", "second", "whole")} for r in MODES}
            checksum = hashlib.sha256()
            examples = {}
            for seed in range(left, right + 1):
                tables = {}
                for arm in MODES:
                    table = build(seed, kind, scene, arm, tables.get("local"))
                    tables[arm] = table
                    checksum.update(json.dumps(table, separators=(",", ":")).encode())
                    for part, sel in (
                        ("first", slice(48)),
                        ("second", slice(48, None)),
                        ("whole", slice(None)),
                    ):
                        vals, begin, effect = report(tables["now"][sel], table[sel])
                        tally[arm][part].update(vals)
                        if part == "whole" and arm == "local":
                            e = {
                                "seed": seed,
                                "wait": begin,
                                "effect": effect,
                                **{k: vals[k] for k in ("harmed", "joint", "saved", "slower")},
                            }
                            for k in (
                                "first",
                                "joint",
                                "harmed",
                                "positive_with_harm",
                                "clean",
                                "changed",
                            ):
                                if k == "first" or vals[k]:
                                    examples.setdefault(k, e)
            assert expected["trace_digest"] == checksum.hexdigest(), (kind, scene, "trace")
            assert tally == expected["counts"] and examples == expected["samples"], (
                kind,
                scene,
            )
        scores = group["scenes"]["aligned"]["counts"]
        n = right - left + 1
        hits = scores["local"]["whole"]["joint"]
        assert group["coverage"] == (hits / n >= 0.25)
        assert group["timing"] == ((hits - scores["shuffle"]["whole"]["joint"]) / n > 0.1)
        print(kind, left, right, "all ticks, choices, first cases and costs agree", flush=True)
    assert data["passed"] == all(
        x["coverage"] and x["timing"] for x in data["devices"].values()
    )


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Assertions required")
    for f in sys.argv[1:] or ["primary_dev.json", "primary_hold.json"]:
        verify(Path(__file__).resolve().parent / f)
