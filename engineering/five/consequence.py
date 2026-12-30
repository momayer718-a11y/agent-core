"""Delete a single switch. The alternative makes its own later decisions."""

from collections import Counter, defaultdict
from hashlib import sha256
from pathlib import Path
import argparse
import json

from streak import blocks, change, work, operate, measure, outcome

SETS = {"dev": (561, 568), "hold": (65001, 65256)}
HOME = Path(__file__).resolve().parent
LIMITS = (1, 4, 16, "all")


def history(prefix):
    return [
        [(row[s][2] - row[s][0], row[s][-1] - row[s][0]) for row in prefix[-16:]]
        for s in range(2)
    ]


def follow(waves, kind, actual, i, cancel):
    past = history(actual[max(0, i - 16) : i])
    trace = []
    for n in range(i, 96):
        duo, head, fee = waves[n]
        submits = []
        for s, (a, prep, _, _) in enumerate(duo):
            if prep:
                wait = 1
            elif cancel is None or (n == i and s in cancel):
                wait = past[s][-1][0] if past[s] else 0
            else:
                wait = change(past[s])
            submits.append(a + wait)
        pair = []
        for s, (a, prep, demand, _) in enumerate(duo):
            send = submits[s]
            start = send
            if send == submits[1 - s]:
                start += fee + int(kind == "gate" and head != s)
            finish = start + demand
            past[s] = past[s][-15:] + [(send - a, finish - a)]
            pair.append((a, prep, send, start, finish))
        trace.append(tuple(pair))
    return trace


def alternatives(seed, kind):
    waves = work(blocks(seed)["lasting"], kind, "aligned")
    actual = operate(waves, kind, "range")
    standard = {"now": operate(waves, kind, "now"), "actual": actual}
    for idx in (0, 4, 16, 48):
        standard[str(idx)] = actual[:idx] + follow(waves, kind, actual, idx, None)
    assert standard["0"] == operate(waves, kind, "copy")
    yield standard
    for idx in range(4, 96):
        changes = [
            s
            for s, (a, f, h, _, _) in enumerate(actual[idx])
            if not f and h - a != actual[idx - 1][s][2] - actual[idx - 1][s][0]
        ]
        targets = [[s] for s in changes]
        if len(changes) == 2:
            targets.append([0, 1])
        for sides in targets:
            rows = follow(waves, kind, actual, idx, sides)
            assert [s for s in (0, 1) if actual[idx][s][2] != rows[0][s][2]] == sides
            yield idx, sides, len(changes) == 2, rows


def result(old, new, n):
    x = measure(old, 0, n)
    y = measure(new, 0, n)
    both = all(a[1] > b[1] for a, b in zip(x, y, strict=True))
    stats = outcome(x, y)
    return dict(
        cases=1,
        both=int(both),
        joint=stats["joint"],
        harmed=stats["harmed"],
        intact=int(stats["slower"] == 0),
        slower=stats["slower"],
        net=stats["saved"],
    )


def snapshot(rows, n):
    return [list(x[1:4]) for x in measure(rows, 0, n)]


def accumulate(kind, first, last):
    signature = sha256()
    totals = defaultdict(Counter)
    events = {
        name: defaultdict(lambda: defaultdict(Counter))
        for name in ("unilateral", "alone", "together", "double")
    }
    tips = {}
    per_day = Counter()
    for seed in range(first, last + 1):
        seq = alternatives(seed, kind)
        controls = next(seq)
        actual = controls["actual"]
        totals0 = measure(controls["now"], 0, 96)
        signature.update(json.dumps(controls, sort_keys=True, separators=(",", ":")).encode())
        for key, trace in controls.items():
            totals[key].update(outcome(totals0, measure(trace, 0, 96)))
        day = Counter()
        for i, sides, double, other in seq:
            signature.update(
                json.dumps([i, sides, double, other], separators=(",", ":")).encode()
            )
            real = actual[i:]
            diff = [v[4] - u[4] for u, v in zip(real[0], other[0], strict=True)]
            fate = "slower" if max(diff) < 0 else "faster" if min(diff) > 0 else "other"
            categories = (
                ["double"]
                if len(sides) > 1
                else ["unilateral", "together" if double else "alone"]
            )
            for h in LIMITS:
                length = 96 - i if h == "all" else h
                if length > 96 - i:
                    for group in categories:
                        events[group][fate][str(h)]["short"] += 1
                    continue
                stats = result(other, real, length)
                for group in categories:
                    events[group][fate][str(h)].update(stats)
                if h == 1:
                    collision = int(real[0][0][2] == real[0][1][2])
                    for group in categories:
                        events[group][fate]["1"]["collision"] += collision
                if len(sides) == 1 and fate == "slower":
                    label = None
                    if h == 1:
                        label = "first"
                    if h == 16:
                        label = "paid" if stats["both"] else "failed"
                        day[label] += 1
                    if label and label not in tips:
                        tips[label] = dict(
                            seed=seed,
                            job=i + 1,
                            side=sides[0],
                            both_changed=double,
                            actions=[
                                [job[2] - job[0] for job in branch[0]]
                                for branch in (real, other)
                            ],
                            spans={
                                str(u): [snapshot(branch, u) for branch in (real, other)]
                                for u in sorted(
                                    set([1, min(4, 96 - i), min(16, 96 - i), 96 - i])
                                )
                            },
                        )
        per_day["eligible" if day else "empty"] += 1
        per_day["any"] += int(day["paid"] > 0)
    focus = events["unilateral"]["slower"]["16"]
    return dict(
        days=totals,
        windows=events,
        examples=tips,
        opportunity_days=per_day,
        passed=focus["cases"] > 0 and focus["both"] * 4 >= focus["cases"],
        digest=signature.hexdigest(),
    )


def study(group):
    a, b = SETS[group]
    items = {k: accumulate(k, a, b) for k in ("gate", "dock")}
    return dict(first=a, last=b, devices=items, passed=all(t["passed"] for t in items.values()))


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("enable assertions")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("group", choices=SETS)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    summary = study(args.group)
    if args.check:
        assert summary == json.loads((HOME / f"cost_{args.group}.json").read_bytes())
        print("All subsequent decisions, affected streams and costs agree", args.group)
    else:
        print(json.dumps(summary, sort_keys=True, indent=2))
