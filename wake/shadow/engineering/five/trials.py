"""Frozen transfer study. Policy instances never see this script's evaluations."""

from collections import Counter, defaultdict

import bench
import field
import refined
import worker

EXTRA = (("wrongB", refined.wrong), ("B", refined.Guard), ("gate", refined.always),
         ("ignore", refined.ignore), ("mirror", refined.mirror))
SWAP_KEYS = "size plant u v arm owner k status donor x y focal peer total0 total1 joint"


def positions(dates, elapsed):
    high, low = 0, float("inf")
    allowed = []
    for i in range(1, len(dates)):
        gap = dates[i]-dates[i-1]
        high, low = max(high, gap), min(low, gap)
        if gap == high and high-low == 2 and elapsed[i-1] == 2:
            allowed.append(i)
    return allowed


def within(plant, times, guarded):
    fixed = []
    for side in (0, 1):
        old = guarded.actions[side]
        slots = positions(times[side], guarded.elapsed[side])
        sequence = [0]*len(old)
        for i, target in enumerate(slots):
            sequence[target] = old[slots[i-1]]
        if sum(sequence) != sum(old):
            raise ValueError("budget mismatch")
        fixed.append(sequence)
    return field.run(plant, times, fixed=fixed)


def safety(info, times, instance):
    x, y = instance.actions
    for j, (a, b) in enumerate(zip(x, y)):
        info["holds"] += a+b
        info["double_holds"] += a*b
        diff = times[0][j]-times[1][j]
        info["new_clashes"] += int(diff != 0 and diff+a-b == 0)
        info["avoided"] += int(diff == 0 and a != b)
        info["unneeded"] += int(diff != 0 and a != b)
    info["late_up"] += any(sum(t > 4 for t in instance.elapsed[d]) >
                           sum(s == t for s, t in zip(*times)) for d in (0, 1))


def replacement(key, owner, arm, make, k, times, actual, reference, collection):
    """Select a physically observed donor by prefix only, with no outcome search."""
    size, plant, u, v = key
    for candidate in field.calendars(size):
        if candidate[k % size] != (u, v)[1-owner][k % size]:
            continue
        alt = (candidate, v) if owner else (u, candidate)
        other = collection[(size, plant, *alt, arm)]
        if any(any(bits[:k]) for bits in other.actions) or other.actions[owner][k]:
            continue
        if other.elapsed[owner][:k] == actual.elapsed[owner][:k]:
            continue
        replay = field.run(plant, times, make=make, transplant=(owner, k, other))
        if any(actual.actions[d][:k] != replay.actions[d][:k] or
               actual.elapsed[d][:k] != replay.elapsed[d][:k] for d in (0, 1)):
            raise ValueError("a changed past")
        if replay.actions[owner][k] or replay.actions[1-owner][k] != actual.actions[1-owner][k]:
            raise ValueError("unexpected replacement action")
        immediate = [replay.elapsed[d][k] - actual.elapsed[d][k] for d in (owner, 1-owner)]
        full = [sum(a)-sum(b) for a, b in zip(replay.elapsed, actual.elapsed)]
        joint = int(bench.evaluate(reference, replay)[0]["joint"])
        return ("moved", candidate, *map(bench.encode, replay.actions), *immediate, *full, joint)
    return ("missing",) + ("",)*8


def swaps(collection):
    lines = []
    counts = defaultdict(Counter)
    for key, times in bench.worlds((4, 5)):
        n = len(times[0])
        plant = key[1]
        reference = field.run(plant, times, fixed=field.constant_plan(n, 0))
        for arm, make in (("A", worker.Worker), ("B", refined.Guard)):
            stats = counts[f"{key[0]}_{plant}_{arm}"]
            stats["worlds"] += 1
            actual = collection[key+(arm,)]
            was_joint = bench.evaluate(reference, actual)[0]["joint"]
            k = next((j for j, pair in enumerate(zip(*actual.actions)) if any(pair)), None)
            stats["silent" if k is None else "active"] += 1
            for owner in (0, 1):
                if k is None or not actual.actions[owner][k]:
                    result = ("none" if k is None else "peer",) + ("",)*8
                else:
                    result = replacement(key, owner, arm, make, k, times, actual, reference, collection)
                    if result[0] == "moved":
                        stats["immediate_changed"] += bool(result[4] or result[5])
                        stats["own_better"] += result[4] < 0
                        stats["own_worse"] += result[4] > 0
                        stats["sum_changed"] += bool(result[6] or result[7])
                        stats["joint_lost"] += int(was_joint and not result[-1])
                        stats["joint_gained"] += int(not was_joint and result[-1])
                stats[result[0]] += 1
                lines.append((*key, arm, owner, 0 if k is None else k+1, *result))
    return bench.csv_text(SWAP_KEYS, lines), counts


def transfer():
    summaries = defaultdict(Counter)
    risk = defaultdict(Counter)
    examples, collection, lines = {}, {}, []
    for key, times in bench.worlds((4, 5)):
        size, plant, u, v = key
        series = dict(bench.arms(plant, times, additions=EXTRA))
        series["slotB"] = within(plant, times, series["B"])
        for name, instance in series.items():
            metrics, line = bench.evaluate(series["now"], instance)
            lines.append((*key, name, *line))
            summaries[size, plant, name].update(metrics)
            if name in ("A", "B"):
                collection[key+(name,)] = instance
            if plant == "power" and name in ("A", "B", "ignore", "mirror", "gate"):
                safety(risk[f"{size}_{name}"], times, instance)
                for category in ("joint", "hurt", "net_down_failed"):
                    if metrics[category]:
                        examples.setdefault(f"{size}_{name}_{category}", dict(
                            u=u, v=v, actions=instance.actions, elapsed=instance.elapsed,
                            base=series["now"].elapsed))
    swap_log, details = swaps(collection)
    return {"decisions.csv": bench.csv_text(bench.LOG_KEYS, lines),
            "held.csv": bench.summarize(summaries), "swaps.csv": swap_log,
            "pairs.json": bench.nice(dict(examples=examples, power=risk, swaps=details))}
