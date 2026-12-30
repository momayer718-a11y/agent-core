"""Registered second trial. Run new schedules, keeping all abstentions."""

import argparse
import hashlib
import json
from collections import Counter

from control import match
from study import HERE, intervals, material, trace
from worlds import (
    CUT,
    DEVICES,
    MODES,
    Sight,
    after,
    first,
    grade,
    lines,
    observe,
    operate,
    past,
    ready,
)

DEVELOP = range(161, 171)
FRESH = range(52001, 52401)
SCENES = MODES + ("exit",)
LIMIT = 8


def gate_out(times, gate):
    """Both supply lines must reach the same consumer door."""
    return tuple(ready(t, gate, None) for t in times)


def sense(logs, meter, mode, pos, gate):
    sight = observe(logs, meter, mode, pos, gate)
    if mode == "exit":
        return Sight(gate_out(sight.take, gate), sight.free, sight.through)
    return sight


def score(device, rows, gate, logs, mode, pos, meter):
    if mode != "exit":
        return grade(device, rows, mode, pos, gate, logs, meter)
    exterior = gate_out(logs[meter].take, gate)
    # Find the first appointment outside the shared blockage, prior to the rush.
    index = next(i for i, (t, _) in enumerate(rows) if not gate[0] <= t < gate[1])
    assert index < 10
    acts = []
    for i in (0, 1):
        trial = list(logs)
        trial[i] = operate(
            device, rows, gate if i == pos else None, logs[i].take[index]
        )
        assert trial[i].take != logs[i].take
        if gate_out(trial[meter].take, gate) != exterior:
            acts.append(i)
    assert len(acts) == 1
    wrong = tuple(t for (t, _), u in zip(rows, exterior, strict=True) if u - t > 5)
    return acts[0], wrong


def threshold(sight, bounds, lane):
    lo, hi = bounds[lane]
    # Try the extra ticks one by one and directly enumerate admissible returns.
    for d in range(LIMIT + 1):
        if match(sight.take, sight.free[lane], sight.through[lane], lo, hi + d):
            return d
    return None


def read(sight, bounds, names=("M", "N"), reverse=False):
    result = trace(material(sight, bounds, names, reverse), CUT, max_lag=LIMIT)
    current, check = result["fixed"], result["lag_check"]
    source = None
    if current["state"] == "unique":
        source = names.index(current["sources"][0])
    safe = source if check["survives"] else None
    minimum = tuple(check["by_source"].get(s, {}).get("min_lag") for s in names)
    assert minimum == tuple(threshold(sight, bounds, i) for i in range(2))
    end = max(sight.take)
    for d, expected in [(0, result["complete"]), (LIMIT, check["complete"])]:
        assert expected == all(
            end + limits[1] + d <= through
            for limits, through in zip(bounds, sight.through, strict=True)
        )
    assert (source is not None) == (result["complete"] and minimum.count(0) == 1)
    assert (safe is not None) == (
        source is not None and check["complete"] and minimum.count(None) == 1
    )
    return (source, safe, minimum, check["state"], check["first_addition"])


def freeze(device, seed):
    opening, gate = first(seed)
    bound = intervals(past(device, seed))
    plans = {}
    for mode in SCENES:
        for pos in (0, 1):
            work = lines(device, opening, mode, pos, gate)
            for s in (0, 1):
                record = sense(work, s, mode, pos, gate)
                answer = read(record, bound)
                assert answer == read(record, bound, ("Z", "first"), True)
                plans[mode, pos, s] = (record, answer)
    return plans


def run(device, seeds):
    totals = {k: Counter() for k in SCENES}
    minimum = {k: Counter() for k in SCENES}
    digests = {k: hashlib.sha256() for k in SCENES}
    for seed in seeds:
        decisions = freeze(device, seed)
        opening, gate = first(seed)
        # No future appointments were created until the predictions were fixed.
        common = opening + after(seed)
        wide = opening + after(seed, quiet=True)
        for (mode, pos, s), (record, answer) in decisions.items():
            rows = wide if mode == "quiet" else common
            logs = lines(device, rows, mode, pos, gate)
            assert record == sense(logs, s, mode, pos, gate)
            true, errors = score(device, rows, gate, logs, mode, pos, s)
            a, b, mins, state, extra = answer
            c = totals[mode]
            c["runs"] += 1
            c["orders"] += len(rows)
            c["scoring_stalls"] += 2
            c["first_errors"] += bool(errors)
            c["already_failed"] += int(bool(errors) and errors[0] <= CUT)
            c["incomplete_after"] += state == "incomplete"
            if record == decisions[mode, pos, 1 - s][0]:
                c["indistinguishable"] += 1
                assert answer == decisions[mode, pos, 1 - s][1]
            if a is not None and b is None:
                c["withdrawn"] += 1
                c["correct_withdrawn"] += a == true
                c["incorrect_withdrawn"] += a != true
                minimum[mode][str(extra)] += 1
            for tag, decision in (("original", a), ("retained", b)):
                if decision is None:
                    continue
                c[tag + "_answers"] += 1
                c[tag + "_wrong"] += decision != true
                if errors and errors[0] > CUT:
                    c[tag + "_timely"] += 1
                    c[tag + "_timely_right"] += decision == true
                    c[tag + "_timely_wrong"] += decision != true
            digests[mode].update(
                (json.dumps([seed, pos, s, answer, true, errors]) + "\n").encode()
            )
    main, decoy, exit_case = (totals[m] for m in ("gate", "decoy", "exit"))
    checks = {
        "decoy": decoy["original_wrong"] > 0 and decoy["retained_answers"] == 0,
        "retention": 3 * main["retained_timely_right"]
        >= main["original_timely_right"]
        > 0,
        "no_timely_mistake": not main["retained_timely_wrong"],
        "negative_conditions": all(
            not totals[m]["retained_answers"] for m in ("steady", "both", "late")
        ),
    }
    outside = (
        exit_case["retained_wrong"] > 0
        and exit_case["indistinguishable"] == len(seeds) * 4
    )
    for mode, total in totals.items():
        assert total["runs"] == len(seeds) * 4
        assert (
            total["original_answers"] == total["withdrawn"] + total["retained_answers"]
        )
        assert (
            total["original_wrong"]
            == total["incorrect_withdrawn"] + total["retained_wrong"]
        )
        assert total["withdrawn"] == sum(minimum[mode].values())
    return dict(
        counts=totals,
        delay_to_add=minimum,
        expectations=checks,
        passed=all(checks.values()),
        shared_exit_failure=outside,
        digest={m: h.hexdigest() for m, h in digests.items()},
    )


def trial(seeds):
    return {
        "first": seeds.start,
        "last": seeds.stop - 1,
        "device": {k: run(k, seeds) for k in DEVICES},
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=["dev", "held", "check"])
    mode = parser.parse_args().mode
    if not __debug__:
        raise SystemExit("enable assertions")
    if mode == "check":
        saved = json.loads((HERE / "transfer.json").read_bytes())
        assert saved == {"development": trial(DEVELOP), "fresh": trial(FRESH)}
        print(
            "New and original decisions, clocks, delay bounds and causal controls agree"
        )
    else:
        print(
            json.dumps(
                trial(DEVELOP if mode == "dev" else FRESH), indent=2, sort_keys=True
            )
        )
