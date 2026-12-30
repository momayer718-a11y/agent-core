"""Independent tick-by-tick replay and direct enumeration of the two hypotheses.

No imports from the product, the event simulators or their scoring implementation.
The only shared data are the public seeds, stream names and result files.
"""

import hashlib
import json
import random
from collections import Counter
from functools import lru_cache
from pathlib import Path

HOME = Path(__file__).resolve().parent


def r(seed, part):
    return random.Random(int(hashlib.sha256(f"{seed}/{part}".encode()).hexdigest(), 16))


def inputs(seed):
    def easy(n, a, b):
        dates = r(seed, a)
        cost = r(seed, b)
        return tuple(
            (7 + 17 * i + dates.randint(0, 1), cost.randrange(4, 8)) for i in range(n)
        )

    history = easy(64, "old-times", "old-sizes")
    head = easy(10, "opening", "sizes")
    lengths = r(seed, "needs")
    gaps = r(seed, "rush")
    gentle = r(seed, "wide")
    busy, light = [], []
    date = 184
    for i in range(22):
        n = lengths.randrange(4, 8)
        if i:
            date += gaps.randrange(1, 5)
        busy.append((date, n))
        light.append((184 + 17 * i + (gentle.randint(0, 1) if i else 0), n))
    blocker = r(seed, "passer")
    start = blocker.randrange(164)
    return (
        history,
        head + tuple(busy),
        head + tuple(light),
        tuple(range(start, start + blocker.randrange(2, 9))),
    )


@lru_cache(maxsize=128)
def ticks(rows, closed, device, hold=None):
    """Brute force every clock tick. Free vehicles and replenish before serving."""
    tank = device == "tank"
    levels = 9
    fleet = []
    taken = []
    signals = []
    entry = 0
    for clock in range(rows[-1][0] + len(rows) * 10 + 20):
        if tank:
            if levels < 9:
                levels += 1
                if levels == 9:
                    signals.append(clock)
        else:
            fleet = [n - 1 for n in fleet]
            signals.extend([clock] * fleet.count(0))
            fleet = [n for n in fleet if n]
        if entry == len(rows) and levels == 9 and not fleet:
            break
        if clock in closed or clock == hold:
            continue
        while entry < len(rows) and rows[entry][0] <= clock:
            amount = rows[entry][1]
            if tank:
                if levels < amount:
                    break
                levels -= amount
            else:
                if len(fleet) == 2:
                    break
                fleet.append(amount)
            taken.append(clock)
            entry += 1
    assert entry == len(rows) and not fleet and levels == 9
    return tuple(taken), tuple(signals)


def match(takes, seen, through, lo, hi):
    # Enumerate the possible return indices. In this prefix each take can
    # overlap at most one real return in a given stream.
    def attempt(i, used):
        if i == len(takes):
            return True
        t = takes[i]
        if t + hi > through:
            return attempt(i + 1, used)
        return any(
            k not in used and lo <= z - t <= hi and attempt(i + 1, used | {k})
            for k, z in enumerate(seen)
        )

    return attempt(0, set())


def read(outer, returns, limit, lo, hi):
    choices = tuple(i for i in range(2) if match(outer, returns[i], limit[i], lo, hi))
    done = all(s >= max(outer) + hi for s in limit)
    if not choices:
        return "conflict", choices, None
    if not done:
        return "incomplete", choices, None
    if len(choices) > 1:
        return "multiple", choices, None
    return "unique", choices, choices[0]


def gap(a, b):
    return next((n for n in range(180) if a.count(n) != b.count(n)), None)


def reference(device, seed, mode, position):
    historic, busy, light, gate = inputs(seed)
    rows = light if mode == "quiet" else busy
    times, ended = ticks(historic, (), device)
    deltas = list(map(lambda y, x: y - x, ended, times))
    lo, hi = min(deltas), max(deltas)
    assert (lo, hi) == (4, 7)
    stops = [(), ()]
    if mode == "both":
        stops = [gate, gate]
    elif mode in ("gate", "quiet", "late", "shadow"):
        stops[position] = gate
    runs = [ticks(rows, block, device) for block in stops]
    gaps = [179, 179]
    if mode == "late":
        gaps[position] = 115
    actual = [tuple(t for t in a if t < 180) for a, _ in runs]
    free = [tuple(t for t in runs[i][1] if t <= gaps[i]) for i in (0, 1)]
    if mode == "decoy":
        free[position] = tuple(gate[-1] + 1 if t in gate else t for t in free[position])
    seen = [read(a, free, gaps, lo, hi) for a in actual]
    hit = any(a != tuple(t for t, n in rows[:10]) for a in actual)
    out = []
    for meter in range(2):
        true = meter ^ (mode == "shadow")
        real = runs[true][0]
        outcomes = []
        for i in range(2):
            trial = runs.copy()
            trial[i] = ticks(rows, stops[i], device, runs[i][0][0])
            assert trial[i][0] != runs[i][0]
            outcomes.append(trial[true][0] != real)
        assert sum(outcomes) == 1
        true = outcomes.index(True)
        errors = [d for (d, _), t in zip(rows, real, strict=True) if t - d > 5]
        t = errors[0] if errors else None
        state, choices, pick = seen[meter]
        other = seen[1 - meter][2]
        alarm = pick is not None
        in_time = alarm and t is not None and t > 180
        count = Counter()

        def put(label, n=1):
            count[label] += int(n)

        put("runs")
        put("orders", 32)
        put("interventions", 2)
        put("renamed")
        put("state_" + state)
        put("fixed_" + str(len(choices)))
        if actual[0] == actual[1]:
            put("same_sight")
        if hit:
            put("gate_hit")
        if actual[0] != actual[1]:
            put("physical_split")
        if free[0] != free[1]:
            put("dial_split")
        if alarm and other is not None:
            put("both_answer")
            put("flip" if other != pick else "unchanged")
        put("old_wrong", len(errors))
        put("failure" if errors else "clean")
        if errors and t <= 180:
            put("too_early")
        if alarm:
            put("chosen")
            put("right" if true == pick else "wrong")
            n = sum(x > 180 for x in errors)
            put("pause_bad", n)
            put("pause_good", 22 - n)
            if in_time:
                put("before_first")
                put("in_time" if pick == true else "misled")
                for label, calc in [("last_x2", max), ("busy_x2", len)]:
                    a, b = calc(free[true]), calc(free[1 - true])
                    put(label, 2 if a > b else int(a == b))
                put("random_x2")
            else:
                put("after_first" if errors else "quiet_answer")
        elif errors:
            put("no_answer_on_failure")
        put("unprevented", len(errors) - count["pause_bad"])
        times = {
            "T": t,
            "first_take_split": gap(*actual),
            "first_dial_split": gap(*free),
            "read_at": 180 if alarm else None,
            "lead": t - 180 if in_time else None,
        }
        out.append(
            (
                [seed, position, meter, times, state, choices, pick, true, dict(count)],
                free,
                actual,
            )
        )
    return out


def audit(data):
    start, end = data["seeds"]
    assert (start, end) in ((61, 66), (51001, 51320))
    for device in ("cart", "tank"):
        group = data["devices"][device]
        assert group["windows"] == {"(4, 7)": end - start + 1}
        for mode, reported in group["modes"].items():
            totals = Counter()
            times = {}
            digest = hashlib.sha256()
            for seed in range(start, end + 1):
                for pos in range(2):
                    for row, _, _ in reference(device, seed, mode, pos):
                        totals.update(row[-1])
                        digest.update((json.dumps(row, sort_keys=True) + "\n").encode())
                        for key, t in row[3].items():
                            if t is not None:
                                times.setdefault(key, Counter())[str(t)] += 1
            totals["forced_errors_at_least"] = totals["same_sight"] // 2
            assert totals == Counter(reported["counts"]), (
                device,
                mode,
                totals,
                reported["counts"],
            )
            assert times == reported["histograms"]
            assert digest.hexdigest() == reported["rows_digest"], (device, mode)
        print(
            device,
            start,
            end,
            "tick simulation, exclusive fits and row digests agree",
            flush=True,
        )


if __name__ == "__main__":
    for file in ["dev.json", "counts.json"]:
        audit(json.loads((HOME / file).read_bytes()))
