"""A single choice made twice. Only the realized course survives to the next job."""

from collections import Counter, defaultdict
from hashlib import sha256
import argparse
import json
from pathlib import Path

from streak import KINDS, blocks, change, work, operate, measure, outcome

HERE = Path(__file__).resolve().parent
GROUPS = {"dev": (541, 548), "hold": (64001, 64320)}
CONDITIONS = ("lasting-aligned", "fresh-aligned", "lasting-offset", "lasting-free")
DAILY = ("actual", "paired", "left", "right")
CHECKS = ("copy", "replace", "now")


def move(rows, name):
    hold = [[0] * 96 for _ in range(2)]
    buckets = defaultdict(list)
    for i, (a, b) in enumerate(rows):
        buckets[i // 48, a[1], b[1]].append(i)
    for ids in buckets.values():
        for side in (0, 1):
            shift = len(ids) // 2 if name in ("paired", ("left", "right")[side]) else 0
            for j, index in enumerate(ids):
                origin = rows[ids[(j + shift) % len(ids)]][side]
                hold[side][index] = origin[2] - origin[0]
            assert sum(hold[side][i] for i in ids) == sum(
                rows[i][side][2] - rows[i][side][0] for i in ids
            )
    return hold


def swap(memory):
    wait = memory[-1][0]
    for w, t in reversed(memory[:-1]):
        if w == wait:
            # Keeping the same wait makes matching total equivalent to matching post time.
            return change(memory[:-1] + [(wait, t)])
    return change(memory)


def classify(forks):
    delta = [late - now for now, late in zip(*forks, strict=True)]
    if max(delta) < 0:
        return "yield", 1
    if min(delta) > 0:
        return "go", 0
    if max(delta) == min(delta) == 0:
        return "unchanged", None
    return ("opposed" if min(delta) < 0 < max(delta) else "one_changes"), None


def generate(seed, kind, condition):
    pace, scene = condition.split("-")
    waves = work(blocks(seed)[pace], kind, scene)
    actual = operate(waves, kind, "range")
    base = operate(waves, kind, "now")
    daily = {}
    for tag in DAILY:
        test = actual if tag == "actual" else operate(waves, kind, "move", move(actual, tag))
        stats = outcome(measure(base, 0, 96), measure(test, 0, 96))
        stats["coincide"] = sum(a[2] == b[2] for a, b in test)
        daily[tag] = stats
    if scene == "aligned":
        for k in ("coincide", "saved", "held"):
            assert daily["paired"][k] == daily["actual"][k]
    past = [[], []]
    entries = []
    for i, pair in enumerate(actual):
        for side, (a, prep, sent, _, done) in enumerate(pair):
            memory = past[side]
            if not prep and i >= 4:
                actions = [sent - a, memory[-1][0], swap(memory), 0]
                opposite = pair[1 - side]
                delays = [[0], [0]]
                delays[1 - side][0] = opposite[2] - opposite[0]
                costs = []
                for act in (0, 1):
                    delays[side][0] = act
                    forks = operate([waves[i]], kind, "forced", delays)[0]
                    costs.append([x[-1] - x[0] for x in forks])
                assert costs[actions[0]] == [x[-1] - x[0] for x in pair]
                label, target = classify(costs)
                entries.append([i + 1, side, actions, costs, label, target])
            past[side] = memory[-15:] + [(sent - a, done - a)]
    return daily, entries


def tabulate(first, last, kind, condition, producer=generate):
    costs = {k: Counter() for k in DAILY}
    totals = {k: Counter() for k in ("early", "late", "whole")}
    direction = {k: Counter() for k in CHECKS}
    examples = {}
    signature = sha256()
    for seed in range(first, last + 1):
        by_day, lines = producer(seed, kind, condition)
        signature.update(
            json.dumps([seed, by_day, lines], separators=(",", ":"), sort_keys=True).encode()
        )
        for name, values in by_day.items():
            costs[name].update(values)
        balance = Counter()
        for job, side, actions, views, label, desired in lines:
            record = dict(
                seed=seed, job=job, side=side, actions=actions, elapsed=views, category=label
            )
            examples.setdefault("first", record)
            added = Counter(eligible=1)
            added[label] += 1
            used = int(actions[0] == desired)
            added["correct"] = used
            added["chosen_wait"] = actions[0]
            for j, other in enumerate(CHECKS, 1):
                hit = int(actions[j] == desired)
                diff = used - hit
                added[other] = hit
                added[other + "_better"] = int(diff > 0)
                added[other + "_worse"] = int(diff < 0)
                added[other + "_tie"] = int(diff == 0)
                added[other + "_changed"] = int(actions[j] != actions[0])
                balance[other] += diff
                if diff:
                    examples.setdefault(other + ("_fixed" if diff > 0 else "_broke"), record)
            totals["whole"].update(added)
            totals["early" if job <= 48 else "late"].update(added)
        for k in CHECKS:
            direction[k]["won" if balance[k] > 0 else "lost" if balance[k] < 0 else "tie"] += 1
    total = totals["whole"]
    for k in CHECKS:
        assert sum(direction[k].values()) == last - first + 1
        assert total["correct"] - total[k] == total[k + "_better"] - total[k + "_worse"]
    return dict(
        counts=totals,
        daily=costs,
        days=direction,
        examples=examples,
        digest=signature.hexdigest(),
    )


def study(group):
    a, b = GROUPS[group]
    devices = {
        kind: {case: tabulate(a, b, kind, case) for case in CONDITIONS} for kind in KINDS
    }
    tests = {}
    for kind, records in devices.items():
        c = records["lasting-aligned"]["counts"]["whole"]
        tests[kind] = all(c["correct"] > c[method] for method in ("copy", "replace"))
    return dict(first=a, last=b, devices=devices, tests=tests, passed=all(tests.values()))


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("group", choices=GROUPS)
    ap.add_argument("--check", action="store_true")
    args = ap.parse_args()
    if not __debug__:
        raise SystemExit("enable assertions")
    result = study(args.group)
    if args.check:
        assert result == json.loads((HERE / f"forks_{args.group}.json").read_bytes())
        print("Matched single-action forks, outcomes and paired rotations", args.group)
    else:
        print(json.dumps(result, sort_keys=True, indent=2))
