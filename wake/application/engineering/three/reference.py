"""Independent checks on event order, measured returns and finite-sample ceilings.

These routines use no experiment or prediction modules. The scoring reference
derives affected positions directly from the two assumed resource lifetimes.
"""

import hashlib
import itertools
import json
from collections import Counter, defaultdict
from unittest import TestCase

CHECK = TestCase()


def canonical(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":"))


def fingerprint(obj):
    return hashlib.sha256(canonical(obj).encode()).hexdigest()


def chronology(data):
    schedules = {row["order"]: row for row in data["schedules"]}
    CHECK.assertEqual(set(schedules), {"SQPRO", "SQRPO", "QSPRO", "QSRPO", "QRSPO"})
    for order, item in schedules.items():
        allowed = ""
        for step in order:
            if "SQPRO".startswith(allowed + step):
                allowed += step
            else:
                break
        expected = "advance" if order[0] == "S" else "after" if order[1] == "R" else "onsite"
        CHECK.assertEqual(item["effective_scope"], expected)
        CHECK.assertEqual(item["accepted_prefix"], allowed)
        CHECK.assertEqual(item["prediction_before_result"], order.endswith("PRO"))
    CHECK.assertEqual(data["interruptions"]["plain"]["order"], "QRSPO")
    CHECK.assertEqual(data["last_write"]["order"], "SQRSPO")
    CHECK.assertEqual(data["side_channel"]["order"], "XSQPRO")
    CHECK.assertEqual(data["contests"], {"same": ["new", "same"], "different": ["conflict", "new"]})
    for result in data["interruptions"]["guarded"]:
        CHECK.assertFalse(result["hold"])
        CHECK.assertEqual(result["order"], "SQPRO")
        CHECK.assertEqual(result["next_blocked"], result["cut"] == "before")


def _record(order, answers, live, gone, version, ranges):
    signals = {"starts": sorted([live, gone]), "exited": [gone]}
    trace = [["S", {"signals": signals, "version": version, "ranges": ranges}]]
    for tick, (p, r) in enumerate(zip(order, answers), 1):
        forecasts, receipts = [], []
        for method in sorted([*ranges, "onsite"]):
            key = f"{method}.{tick}"
            forecasts.append({"op": "predict", "tick": tick, "id": key,
                              "query": p, "version": version, "input": fingerprint([signals, p]),
                              "proposal": "ready", "hold": p in ranges.get(method, [live])})
            receipts.insert(0, {"op": "observe", "tick": tick, "id": key, "outcome": r})
        trace.extend([["Q", p], ["P", forecasts], ["R", r], ["O", receipts]])
    return fingerprint(trace)


def _count(samples, method):
    clean = kept = saved = cost = missed = clean_cost = 0
    first_positions = Counter()
    for order, wrong, scopes in samples:
        mask = set(scopes[method])
        saved += len(mask & wrong)
        cost += len(mask - wrong)
        kept += len(set(order) - wrong - mask)
        if not wrong:
            clean += 1
            clean_cost += len(mask)
        else:
            pos = min(order.index(p) for p in wrong)
            if order[pos] in mask:
                first_positions[pos] += 1
            else:
                missed += 1
    onsite = method == "onsite"
    n = len(samples)
    early = 0 if onsite else sum(first_positions.values())
    return {"runs": n, "early": early, "clean": clean, "onsite": n-clean-missed-early,
            "missed": missed, "feedback_only_first": missed, "saved": saved, "cost": cost,
            "retained": kept, "remaining": 4*n-kept-saved-cost, "held": saved+cost,
            "clean_cost": clean_cost, "pending": 0, "unanswered": 0,
            "lead": [0 if onsite else first_positions[i] for i in range(4)]}


def check_field(frozen, records, scores):
    ports = "ABCD"
    choices = list(itertools.permutations(ports, 2))
    orders = {"".join(order) for order in itertools.permutations(ports)}
    expected_setups = {(device, a, b, x, y) for device in ("lock", "file")
                       for a, b in choices for x in ("before", "inside")
                       for y in ("before", "inside", "released")}
    CHECK.assertEqual(len(records), len(expected_setups))
    CHECK.assertEqual({tuple(row[:5]) for row in records}, expected_setups)
    CHECK.assertEqual(frozen["old_rows"], [[p, "ready"] for p in ports] * 6)
    old = dict(frozen["old_rows"])
    version = fingerprint(old)
    known = {}
    samples = defaultdict(list)
    first = {mechanism: defaultdict(Counter) for mechanism in ("lock", "file")}
    for mechanism, live, gone, x, y, runs in records:
        wrong = set()
        if x == "inside":
            wrong.add(live)
        if mechanism == "file" and y == "inside":
            wrong.add(gone)
        ranges = {"live": [live], "gone": [gone], "both": sorted([live, gone]),
                  "fixed1": ["A"], "fixed2": ["A", "B"]}
        known[canonical({"starts": sorted([live, gone]), "exited": [gone]})] = ranges
        CHECK.assertEqual(len(runs), len(orders))
        CHECK.assertEqual({r[0] for r in runs}, orders)
        for order, result, stamp in runs:
            observed = ["busy" if p in wrong else "ready" for p in order]
            CHECK.assertEqual(result, "".join(r[0] for r in observed))
            CHECK.assertEqual(stamp, _record(order, observed, live, gone, version, ranges))
            samples[mechanism].append((order, wrong, ranges | {"onsite": [live]}))
            if wrong:
                first[mechanism][live, gone][min(wrong, key=order.index)] += 1
    CHECK.assertEqual(frozen["policy"], {"old": old, "version": version, "scopes": known})
    ceilings = {}
    for mechanism in samples:
        trials = samples[mechanism]
        reference = {method: _count(trials, method) for method in trials[0][2]}
        CHECK.assertEqual(scores[mechanism], reference)
        # Retrospective ceiling for any pre-query mask of exactly k positions
        # using only (two starts, observed exit), independent of request order.
        ceilings[mechanism] = {}
        for budget in (1, 2):
            masks = list(itertools.combinations(ports, budget))
            ceiling = sum(max(sum(counts[p] for p in group) for group in masks)
                          for counts in first[mechanism].values())
            ceilings[mechanism][str(budget)] = ceiling
    return ceilings
