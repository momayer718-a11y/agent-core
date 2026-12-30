"""Service by single ticks. Independently classify the focal calendar and costs."""

import itertools
import json
import random
import sys
from collections import Counter
from pathlib import Path
from statistics import median

import earlier


def plan(key, num):
    engine = random.Random()
    engine.seed(key)
    shift = 18 + engine.getrandbits(3)
    rolls = [engine.getrandbits(4) for _ in range(48)]
    order = [engine.getrandbits(1) for _ in rolls]
    return shift, [v < num for v in rolls], order


def action(hist, mode):
    if not hist or mode == "now":
        return 0
    elapsed = [v[4] - v[2] for v in hist]
    floor = min(elapsed)
    latest = hist[-1]
    if elapsed[-1] >= 2 * floor + 1:
        return floor
    if latest[1] == 0 or mode == "keep":
        return latest[1]
    spacings = [b[0] - a[0] for a, b in itertools.pairwise(hist)]
    faster = elapsed[-1] == floor
    unusual = len(spacings) > 5 and spacings[-1] < median(spacings[-6:-1])
    if (mode != "fast" and not unusual) or (mode != "gap" and not faster):
        return latest[1]
    return 0


def jobs(a, b, wa, wb, preferred):
    pair = [[v, w, v + w] for v, w in [(a, wa), (b, wb)]]
    busy = 0
    pending = []
    for tick in range(min(a, b), max(a + wa, b + wb) + 7):
        new = [s for s in (preferred, 1 - preferred) if pair[s][2] == tick]
        if len(new) > 1:
            busy = 2
        pending += new
        if busy == 0 and pending:
            k = pending.pop(0)
            pair[k].extend([tick, tick + 2])
            busy = 2
        busy = max(0, busy - 1)
    assert len(pair[0]) == len(pair[1]) == 5
    return pair


def replay(data, shift, mode, mirror=False):
    pos, shorts, ties = data
    rounds = []
    stacks = [[], []]
    for n, t in enumerate(range(12, 577, 12)):
        clocks = [t - int(shorts[n]), t + 5 if n < 6 or shift and n >= pos else t]
        if mirror:
            clocks = clocks[::-1]
        record = jobs(
            *clocks,
            *[action(h, mode) for h in stacks],
            ties[n] if not mirror else 1 - ties[n],
        )
        for column, x in zip(stacks, record, strict=True):
            column.append(x)
        rounds.append(record)
    return rounds


def spans(history, side):
    return [r[side][-1] - r[side][0] for r in history]


def verify(data, spec):
    total = Counter()
    for key in range(data["first"], data["last"] + 1):
        waves = plan(key, earlier.ENV[spec])
        assert waves == earlier.calendar(key, earlier.ENV[spec])
        turn, shorts, ties = waves
        keep = replay(waves, False, "keep")
        plain = replay(waves, False, "now")
        last = range(turn - 4, turn)
        if not all(keep[i][0][1] > 0 and keep[i][1][1] == 0 for i in last):
            continue

        def cost(path, s, last=last):
            values = [path[i][s][4] - path[i][s][0] for i in last]
            return sum(values), max(values), sum(q >= 5 for q in values)

        possible = True
        for s in range(2):
            x, y = cost(keep, s), cost(plain, s)
            possible &= x[0] < y[0] and x[1] <= y[1] and x[2] <= y[2]
        if not possible:
            continue
        total["eligible"] += 1
        stay = replay(waves, False, "both")
        changed = replay(waves, True, "both")
        reference = replay(waves, True, "keep")
        total["false_stop"] += int(any(not r[0][1] for r in stay[turn:]))
        i = next(
            (
                k
                for k in range(turn, 48)
                if shorts[k] and changed[k][0][1] and stay[k][0][1]
            ),
            None,
        )
        if i is None:
            continue
        total["waited_early"] += 1
        free = True
        for name, w in [("stay", stay), ("shift", changed)]:
            old = w[i]
            alt = jobs(old[0][0] + 1, old[1][0], old[0][1], old[1][1], ties[i])
            delta = [spans([old], k)[0] - spans([alt], k)[0] for k in range(2)]
            total[name + "_early_hurt"] += max(delta) > 0
            free &= max(delta) <= 0
        if i >= 47:
            continue
        if any(changed[j][0] != stay[j][0] for j in range(i)):
            continue
        if stay[i][0][:3] != changed[i][0][:3] or changed[i][0][4] == stay[i][0][4]:
            continue
        if changed[: i + 1] != reference[: i + 1] or stay != keep:
            continue
        if any(r[0][1] for r in changed[i + 1 :]) or any(
            not r[0][1] for r in stay[turn:]
        ):
            continue
        ok = True
        for orig, copy in [(stay, changed), (changed, stay)]:
            tape = [x[0][:] for x in orig[: i + 1]]
            tape[-1][-1] = copy[i][0][-1]
            ok &= action(tape, "both") == copy[i + 1][0][1]
        if not ok:
            continue
        if any(
            y > x
            for k in (0, 1)
            for x, y in zip(spans(reference, k), spans(changed, k), strict=True)
        ):
            continue
        if sum(spans(reference, 0)) <= sum(spans(changed, 0)):
            continue
        total["passed"] += 1
        total["free_pass"] += free
    expected = Counter(data["trials"][spec]["counts"]["both"])
    for flag in [
        "eligible",
        "false_stop",
        "waited_early",
        "passed",
        "free_pass",
        "stay_early_hurt",
        "shift_early_hurt",
    ]:
        assert total[flag] == expected[flag], (spec, flag, total[flag], expected[flag])


if __name__ == "__main__":
    if not __debug__ or len(sys.argv) < 2:
        raise SystemExit(2)
    for file in sys.argv[1:]:
        target = json.loads(Path(file).read_bytes())
        group = {701: "dev", 71001: "hold"}[target["first"]]
        check = earlier.collect(group, replay, plan)
        assert target == check
        for spec in earlier.ENV:
            verify(target, spec)
            print(
                spec,
                target["first"],
                target["last"],
                "ticks, moves, exchanges and costs agree",
                flush=True,
            )
