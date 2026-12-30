"""Recompute all counterfactual tails, including the two-sided deletion, from inputs."""

from collections import Counter, defaultdict
from hashlib import sha256
import json
from pathlib import Path
import sys

from paired import assess, input_day, run

HERE = Path(__file__).resolve().parent


def suffix(source, kind, reference, start, cancel):
    memories = [[item[j] for item in reference[max(0, start - 16) : start]] for j in (0, 1)]
    records = []
    for k, (a, b, first, fee) in enumerate(source[start:], start):
        waits = []
        for s, data in enumerate((a, b)):
            past = memories[s]
            if data[1]:
                waits.append(1)
                continue
            offer = int(bool(past) and past[-1][2] > past[-1][0])
            if cancel is not None and (k != start or s not in cancel):
                if len(past) < 4:
                    offer = 0
                else:
                    span = sorted(q[4] - q[2] for q in past)
                    if past[-1][4] - past[-1][2] > (span[0] + span[-1]) / 2:
                        offer = 1 - offer
            waits.append(offer)
        offer = [a[0] + waits[0], b[0] + waits[1]]
        if len(set(offer)) == 1:
            free = offer[first] + fee
            starts = [free, free]
            if kind == "gate":
                starts[1 - first] = free + 1
        else:
            starts = offer
        pair = []
        for s, (due, force, demand) in enumerate((a, b)):
            slot = [due, force, offer[s], starts[s], starts[s] + demand]
            memories[s] = memories[s][-15:] + [slot]
            pair.append(slot)
        records.append(pair)
    return records


def metrics(r, length):
    result = []
    for s in (0, 1):
        costs = [pair[s][4] - pair[s][0] for pair in r[:length]]
        result.append([sum(costs), max(costs), sum(v >= 5 for v in costs)])
    return result


def compare(real, copy, limit):
    cost = metrics(real, limit)
    old = metrics(copy, limit)
    net = [x[0] - y[0] for x, y in zip(old, cost, strict=True)]
    loss = sum(real[k][j][4] > copy[k][j][4] for k in range(limit) for j in (0, 1))
    harm = any(cost[s][j] > old[s][j] for s in range(2) for j in range(3))
    return dict(
        cases=1,
        both=int(min(net) > 0),
        joint=int(min(net) > 0 and not harm),
        harmed=int(harm),
        intact=int(loss == 0),
        slower=loss,
        net=sum(net),
    )


def check(filename):
    info = json.loads((HERE / filename).read_bytes())
    a, b = info["first"], info["last"]
    assert (a, b) in ((561, 568), (65001, 65256))
    assert set(info["devices"]) == {"gate", "dock"}
    for kind, report in info["devices"].items():
        digest = sha256()

        def feed(x):
            digest.update(json.dumps(x, separators=(",", ":"), sort_keys=True).encode())

        fields = defaultdict(Counter)
        totals = {
            s: defaultdict(lambda: defaultdict(Counter))
            for s in ("unilateral", "double", "alone", "together")
        }
        counts = Counter()
        samples = {}
        for seed in range(a, b + 1):
            day = input_day(seed, kind, "lasting-aligned")
            plain = run(day, "now", kind, {}, seed, None)
            active = run(day, "range", kind, {}, seed, None)
            controls = {
                "actual": active,
                "now": plain,
                "0": run(day, "copy", kind, {}, seed, None),
            }
            for start in (4, 16, 48):
                controls[str(start)] = active[:start] + suffix(day, kind, active, start, None)
            feed(controls)
            for name, table in controls.items():
                fields[name].update(assess(plain, table)[0])
            eligible = paid = False
            for i in range(4, 96):
                skip = []
                for s in (0, 1):
                    last = active[i - 1][s]
                    now = active[i][s]
                    if now[1] == 0 and now[2] - now[0] != last[2] - last[0]:
                        skip.append(s)
                for j in [0, 1, 2] if len(skip) == 2 else skip:
                    who = [j] if j < 2 else [0, 1]
                    copy = suffix(day, kind, active, i, who)
                    feed([i, who, len(skip) == 2, copy])
                    real = active[i:]
                    old = [r[-1] for r in copy[0]]
                    new = [r[-1] for r in real[0]]
                    fate = "other"
                    if all(v > w for v, w in zip(new, old, strict=True)):
                        fate = "slower"
                    if all(v < w for v, w in zip(new, old, strict=True)):
                        fate = "faster"
                    groups = (
                        ["double"]
                        if j == 2
                        else ["unilateral", "alone" if len(skip) == 1 else "together"]
                    )
                    for span in (1, 4, 16, "all"):
                        n = len(real) if span == "all" else span
                        if n > len(real):
                            cost = {"short": 1}
                        else:
                            cost = compare(real, copy, n)
                            if span == 1:
                                cost["collision"] = int(real[0][0][2] == real[0][1][2])
                        for group in groups:
                            totals[group][fate][str(span)].update(cost)
                    if fate == "slower" and j < 2:
                        labels = ["first"]
                        if len(real) >= 16:
                            eligible = True
                            ok = all(
                                metrics(real, 16)[s][0] < metrics(copy, 16)[s][0]
                                for s in (0, 1)
                            )
                            paid |= ok
                            labels.append("paid" if ok else "failed")
                        for key in labels:
                            if key not in samples:
                                samples[key] = dict(
                                    seed=seed,
                                    job=i + 1,
                                    side=j,
                                    both_changed=len(skip) == 2,
                                    actions=[[z[2] - z[0] for z in t[0]] for t in (real, copy)],
                                    spans={
                                        str(n): [metrics(real, n), metrics(copy, n)]
                                        for n in {
                                            1,
                                            min(4, len(real)),
                                            min(16, len(real)),
                                            len(real),
                                        }
                                    },
                                )
            counts["eligible" if eligible else "empty"] += 1
            counts["any"] += int(paid)
        assert digest.hexdigest() == report["digest"]
        assert samples == report["examples"] and fields == report["days"]
        assert counts == report["opportunity_days"]
        target = totals["unilateral"]["slower"]["16"]
        assert totals == report["windows"]
        assert report["passed"] == bool(
            target["cases"] and target["both"] / target["cases"] >= 0.25
        )
        print(kind, a, b, "tail replay and all time windows agree", flush=True)
    assert info["passed"] == all(v["passed"] for v in info["devices"].values())


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("enable assertions")
    for f in sys.argv[1:] or ("cost_dev.json", "cost_hold.json"):
        check(f)
