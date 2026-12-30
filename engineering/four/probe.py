"""Can a local record of one counter imbalance change the next delivery?"""

import argparse
import hashlib
import json
from collections import Counter
from heapq import heapreplace

from study import HERE, intervals
from transfer import read, score, sense
from worlds import CUT, DEVICES, Sight, after, first, lines, past, stream

DEV = range(261, 271)
HELD = range(53001, 53401)
SCENARIOS = ("gate", "decoy", "exit", "steady", "extra", "switch")
POLICIES = ("erase", "local", "fixed", "guarded", "oracle")


def remember(uses, own, earliest):
    """Only two local counts and the first time one exceeds the other."""
    eligible = Counter(t + earliest for t in uses)
    returned = Counter(own)
    balance = 0
    for tick in range(CUT):
        balance += eligible[tick]
        balance -= returned[tick]
        if balance < 0:
            return tick
    return None


def choose(sight, bounds):
    flags = tuple(
        remember(sight.take, own, span[0])
        for own, span in zip(sight.free, bounds, strict=True)
    )
    pending = [k for k, t in enumerate(flags) if t is None]
    return (pending[0] if len(pending) == 1 else None), flags


def release_from_local(sight, seed):
    s = stream(seed, "local-signal").randrange(2)
    when = stream(seed, "local-time").randrange(174)
    free = list(sight.free)
    free[s] = tuple(sorted((*free[s], when)))
    return Sight(sight.take, tuple(free), sight.through)


def freeze(device, seed):
    requests, gate = first(seed)
    limits = intervals(past(device, seed))
    decisions = {}
    for mode in SCENARIOS:
        for pos in range(2):
            logs = lines(device, requests, mode, pos, gate)
            assert all(max(log.free) < CUT for log in logs)
            for target in range(2):
                seen = sense(logs, target, mode, pos, gate)
                if mode == "extra":
                    seen = release_from_local(seen, seed)
                winner, flags = choose(seen, limits)
                reverse = Sight(seen.take, seen.free[::-1], seen.through[::-1])
                swapped, swapped_flags = choose(reverse, limits[::-1])
                assert swapped_flags == flags[::-1]
                assert swapped == (None if winner is None else 1 - winner)
                standard, guarded, *_ = read(seen, limits)
                assert read(seen, limits, ("Z", "C"), True)[:2] == (standard, guarded)
                decisions[mode, pos, target] = (winner, flags, standard, guarded)
                if mode == "switch":
                    assert (
                        decisions[mode, pos, target] == decisions["gate", pos, target]
                    )
    return decisions


def serve(device, orders, spare, stall=None):
    # Every line is back to rest before this allocation. The extra cart or
    # four units are held by one side only. There is no change of refill rate.
    last = CUT
    taken = []
    if device == "cart":
        available = [CUT] * (2 + int(spare))
        for t, size in orders:
            when = max(t, last, available[0])
            last = when + (when == stall)
            heapreplace(available, last + size)
            taken.append(last)
    else:
        limit = 9 + 4 * int(spare)
        level = limit
        for t, size in orders:
            when = max(last, t, last + size - level)
            when += int(when == stall)
            level = min(limit, level + when - last) - size
            assert 0 <= level < limit
            last = when
            taken.append(last)
    return tuple(taken)


def later_effect(device, rush, target):
    # A scored fork never provides a signal to either local counter.
    unchanged = [serve(device, rush, False), serve(device, rush, False)]
    changed = []
    for lane in range(2):
        view = unchanged.copy()
        view[lane] = serve(device, rush, False, unchanged[lane][0])
        assert view[lane] != unchanged[lane]
        if view[target] != unchanged[target]:
            changed.append(lane)
    assert len(changed) == 1
    return changed[0]


def late(orders, results):
    return tuple(t for (t, _), out in zip(orders, results, strict=True) if out > t + 5)


def category(old, new):
    if old and not new:
        return "avoided"
    if not old and new:
        return "introduced"
    if old and new:
        if new[0] > old[0]:
            return "postponed"
        if new[0] < old[0]:
            return "sooner"
    return "same"


def days(device, seed, decisions):
    prefix, gate = first(seed)
    rush = after(seed)
    delay = [late(rush, serve(device, rush, boost)) for boost in (False, True)]
    for (mode, pos, who), (winner, marks, old, guarded) in decisions.items():
        logs = lines(device, prefix, mode, pos, gate)
        origin, early = score(device, prefix, gate, logs, mode, pos, who)
        target = later_effect(device, rush, who ^ (mode == "switch"))
        assert (origin != target) == (mode == "switch")
        inside = late(prefix, logs[1 - origin].take)
        all_choices = (None, winner, old, guarded, target)
        for home in (0, 1):
            # Both recipients are scored. A switch trades the consumers,
            # not the original records of the first ten appointments.
            def outcome(location):
                return early + delay[int(location == target)], inside + delay[
                    int(location != target)
                ]

            baseline, other_base = outcome(home)
            no_reserve = early + delay[0]
            for label, pick in zip(POLICIES, all_choices, strict=True):
                destination = home if pick is None else pick
                outside, other = outcome(destination)
                net = len(baseline) - len(outside)
                cost = len(other) - len(other_base)
                yield (
                    seed,
                    mode,
                    pos,
                    who,
                    home,
                    label,
                    pick,
                    marks,
                    origin,
                    target,
                    destination,
                    no_reserve,
                    baseline,
                    outside,
                    other_base,
                    other,
                    net,
                    cost,
                )


def run(device, seeds):
    counters = {m: {label: Counter() for label in POLICIES} for m in SCENARIOS}
    details = {m: Counter() for m in SCENARIOS}
    digest = hashlib.sha256()
    for seed in seeds:
        decision = freeze(device, seed)
        for (mode, pos, who), (pick, flags, original, guarded) in decision.items():
            d = details[mode]
            d["days"] += 1
            d["one_mark"] += sum(t is not None for t in flags) == 1
            d["both_marked"] += all(t is not None for t in flags)
            d["different_from_guarded"] += pick != guarded
            d["different_from_original"] += pick != original
        for row in days(device, seed, decision):
            (
                s,
                mode,
                pos,
                who,
                home,
                label,
                pick,
                marks,
                origin,
                target,
                destination,
                no_reserve,
                baseline,
                outside,
                other_base,
                other,
                net,
                cost,
            ) = row
            c = counters[mode][label]
            c["comparisons"] += 1
            c["decided"] += pick is not None
            c["moved"] += destination != home
            c["moved_toward_external"] += destination != home and destination == target
            c["moved_away_from_external"] += (
                destination != home and destination != target
            )
            c["failed_without_spare"] += bool(no_reserve)
            c["already_failed"] += bool(baseline) and baseline[0] < CUT
            c["failed_at_home"] += bool(baseline)
            c["failed_after"] += bool(outside)
            c["outside_before"] += len(baseline)
            c["outside_after"] += len(outside)
            c["inside_before"] += len(other_base)
            c["inside_after"] += len(other)
            c["outside_saved"] += net
            c["inside_cost"] += cost
            c[category(baseline, outside)] += 1
            digest.update((json.dumps(row) + "\n").encode())
    for mode, table in counters.items():
        for label, c in table.items():
            assert (
                c["comparisons"]
                == len(seeds) * 8
                == sum(
                    c[k]
                    for k in ("avoided", "introduced", "sooner", "postponed", "same")
                )
            )
            assert c["outside_before"] - c["outside_after"] == c["outside_saved"]
            assert c["inside_after"] - c["inside_before"] == c["inside_cost"]
            assert (
                c["failed_at_home"] - c["failed_after"]
                == c["avoided"] - c["introduced"]
            )
            assert (
                c["moved"] == c["moved_toward_external"] + c["moved_away_from_external"]
            )
    local = counters["gate"]["local"]
    checks = {
        "at_least_one_percent": 100 * (local["avoided"] + local["postponed"])
        >= local["comparisons"],
        "no_earlier": local["sooner"] + local["introduced"] == 0,
        "net_benefit_for_external": local["outside_saved"] > 0,
        "steady": not counters["steady"]["local"]["moved"],
    }
    return dict(
        results=counters,
        observations=details,
        digest=digest.hexdigest(),
        checks=checks,
        passed=all(checks.values()),
    )


def evaluate(seeds):
    results = {dev: run(dev, seeds) for dev in DEVICES}
    return dict(
        first=min(seeds),
        last=max(seeds),
        devices=results,
        joint=all(x["passed"] for x in results.values()),
    )


if __name__ == "__main__":
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument("mode", choices=("dev", "held", "check"))
    mode = args.parse_args().mode
    if not __debug__:
        raise SystemExit("enable assertions")
    if mode == "check":
        assert json.loads((HERE / "matrix.json").read_bytes()) == dict(
            development=evaluate(DEV), fresh=evaluate(HELD)
        )
        print("Every local counter, spare placement, first error and net change agrees")
    else:
        print(
            json.dumps(
                evaluate(DEV if mode == "dev" else HELD), indent=2, sort_keys=True
            )
        )
