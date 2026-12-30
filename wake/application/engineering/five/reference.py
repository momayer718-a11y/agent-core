"""A counting model for replaying frozen work, independent of the process code."""

import hashlib
import itertools
import json
from collections import Counter
from unittest import TestCase

TEST = TestCase()


def encode(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"))


def digest(value):
    return hashlib.sha256(encode(value).encode()).hexdigest()


def same(x, y):
    if encode(x) != encode(y):
        TEST.assertEqual(encode(x), encode(y))


def dev_grid():
    forms = [format(i, "03b")*4 for i in range(8)]
    return [[kind, a, b, turn*6] for kind in ["later", "inline", "queue"]
            for a in forms for b in forms for turn in ["01", "10"]]


def simple(memory, now, mismatch):
    stamps = [r[0] for r in memory]+[now]
    keys = [s-t for s, t in zip(stamps[1:], stamps)]
    eligible = [i+1 for i, value in enumerate(keys[:-1]) if (value != keys[-1]) == mismatch]
    if not eligible:
        return 0, None
    last = eligible[-1]
    t, h, done = memory[last]
    return int(not h and done >= t+2), last


def calendar(case):
    return [[8*i+int(value) for i, value in enumerate(seq)] for seq in case[1:3]]


def model(case, fn, mode, normal=None, edit=None, explicit=None):
    """Resolve by counting lost opportunities, with no real storage or grading helpers."""
    times = calendar(case)
    n = len(case[3])
    prior = [[], []]
    log = [[], []]
    conflicts = ""
    encoded = ["", ""]
    issues = []
    for k in range(n):
        moves = []
        for side in range(2):
            raw = times[side][k]
            available = prior[side][:]
            if mode == "erase":
                available = []
            if edit and (side == edit[0]) and k >= edit[1]:
                j = edit[2]
                a, h, old = available[j]
                TEST.assertEqual((h, edit[3]), (0, a+1))
                TEST.assertGreater(old, a+1)
                available[j] = (a, 0, a+1)
            evidence = None
            if mode == "now":
                move = 0
            elif mode == "fixed":
                move = int(k != 0)
            elif mode == "explicit":
                move = explicit[side][k]
            elif mode == "rotate":
                source = 1 + ((k-2) % (n-1)) if k > 0 else 0
                move = int(normal[side][source] in "345")
            else:
                move, evidence = fn(available, raw, mode == "mismatch")
            TEST.assertIn(move, (0, 1))
            if not k:
                TEST.assertFalse(move)
            if move:
                issues.append((raw, side, k, evidence))
            log[side].append([raw, available, move, evidence])
            moves.append(move)
        submission = [times[i][k]+moves[i] for i in (0, 1)]
        late = None
        if submission[0] == submission[1]:
            late = 1-int(case[3][k])
        conflicts += "." if late is None else str(late)
        for i in range(2):
            extra = (2 if case[0] == "later" else 1) if late == i else 0
            encoded[i] += str(moves[i]*3 + extra)
            prior[i].append((times[i][k], moves[i], submission[i]+extra+1))
    change = None
    if mode == "local" and issues:
        _, actor, here, source = min(issues)
        change = [actor, here, source, times[actor][source]+1]
    return [*encoded, conflicts, digest([digest(e) for e in log])], change


def check_block(entry, case, versions):
    same(entry["case"], case)
    expected = {}
    edits = {}
    for mode in ["now", "fixed"]:
        expected[mode] = model(case, None, mode)[0]
    for label, fn in versions.items():
        full, edit = model(case, fn, "local")
        edits[label] = edit
        expected[label] = full
        for mode in ("erase", "mismatch", "rotate", "replace"):
            changed, _ = model(case, fn, mode, full, edit if mode == "replace" else None)
            expected[label+"_"+mode] = changed
            if mode == "rotate":
                for side in range(2):
                    TEST.assertEqual(sum(x in "345" for x in changed[side]),
                                     sum(x in "345" for x in full[side]))
            if mode == "replace" and edit:
                s, k = edit[:2]
                TEST.assertEqual(changed[s][:k], full[s][:k])
                TEST.assertNotEqual(changed[s][k] in "345", full[s][k] in "345")
    same(entry, {"case": case, "arms": expected, "edits": edits})


def decode(trace):
    return [[int(c)//3 + int(c)%3 + 1 for c in word] for word in trace[:2]]


def metrics(durations):
    return [(sum(v), max(v), len([x for x in v if x >= 3])) for v in durations]


def wins(one, two):
    return all(new[0] < old[0] and new[1] <= old[1] and new[2] <= old[2]
               for old, new in zip(one, two))


def difference(case, x, y):
    a, b = decode(x), decode(y)
    old, new = metrics(a), metrics(b)
    gain = [u[0]-v[0] for u, v in zip(old, new)]
    diff = [i-j for u, v in zip(a, b) for i, j in zip(u, v)]
    arrive = calendar(case)
    earliest, effect = [], []
    for s in range(2):
        for k, time in enumerate(arrive[s]):
            if (x[s][k] in "345") != (y[s][k] in "345"):
                earliest.append(time)
            if a[s][k] != b[s][k]:
                effect.append(time+min(a[s][k], b[s][k]))
    fields = dict(count=1, joint=wins(old, new), harmed=any(x1 < y1 for u, v in zip(old, new)
                                                           for x1, y1 in zip(u, v)),
                  neutral=old == new, shift=sum(gain)==0 and max(gain)>0,
                  net=sum(gain), sum_lower=sum(gain)>0, sum_higher=sum(gain)<0,
                  both_totals_lower=min(gain)>0, left_saved=gain[0], right_saved=gain[1],
                  each_safe=min(diff)>=0, itemwise_joint=wins(old, new) and min(diff)>=0,
                  slowed_items=sum(d<0 for d in diff), faster_items=sum(d>0 for d in diff),
                  some_slower=min(diff)<0, same_actions=not earliest, same_outcomes=not effect)
    return {k: int(v) for k, v in fields.items()}, [min(earliest, default=None), min(effect, default=None)]


def delayed(base, candidate, code):
    # At 8*(n-1)+7, exactly the last job of each delayed side is missing.
    actual = metrics(decode(base))
    changed = metrics(decode(candidate))
    left, right = decode(base), decode(candidate)
    m = code in ("base_late", "both_late")
    n = code in ("trial_late", "both_late")
    for s in range(2):
        if m:
            left[s][-1] = 1
        if n:
            right[s][-1] = 1
    assumed, truth = wins(metrics(left), metrics(right)), wins(actual, changed)
    ruled = not m and n and not assumed
    return dict(count=1, true_joint=int(truth), pretend_joint=int(assumed),
                false_joint=int(assumed and not truth), hidden_joint=int(truth and not assumed),
                missing=2*(int(m)+int(n)), pending=int(m or n), impossible=int(ruled),
                open=int((m or n) and not ruled))


def _resource(trace, kind):
    count = len(trace[0])*2
    hold = sum(c in "345" for word in trace[:2] for c in word)
    ties = sum(x != "." for x in trace[2])
    extra = ties * (1 + int(kind == "later"))
    elapsed = sum(map(sum, decode(trace)))
    TEST.assertEqual(elapsed, count+extra+hold)
    return dict(outside=hold, queue=extra, service=count, ties=ties,
                retries=ties if kind != "queue" else 0, duration=elapsed)


def verify(cases, versions, ledger, summary):
    TEST.assertEqual(len(cases), len(ledger))
    aggregate, costs, delayed_scores, timeline = {}, {}, {}, []
    labels = list(versions)
    for case, trial in zip(cases, ledger):
        check_block(trial, case, versions)
        arms = trial["arms"]
        kind = case[0]
        scores = aggregate.setdefault(kind, {})
        resources = costs.setdefault(kind, {})
        incomplete = delayed_scores.setdefault(kind, {})
        moments = {}
        comparisons = {name: ("now", name) for name in arms if name != "now"}
        for label in labels:
            tests = ["fixed", label+"_mismatch", label+"_rotate", label+"_replace"]
            if label != labels[0]:
                tests.append(labels[0])
            for base in tests:
                comparisons[label+"_vs_"+base] = (base, label)
            report = incomplete.setdefault(label, {})
            for scenario in ["complete", "base_late", "trial_late", "both_late"]:
                report.setdefault(scenario, Counter()).update(delayed(arms["now"], arms[label], scenario))
        details = {}
        for name, (base, other) in comparisons.items():
            diff, moments_for_case = difference(case, arms[base], arms[other])
            scores.setdefault(name, Counter()).update(diff)
            details[name] = moments_for_case
        for name, trace in arms.items():
            resources.setdefault(name, Counter()).update(_resource(trace, kind))
        for label in labels:
            moments[label] = details[label]+details[label+"_vs_"+label+"_replace"]
        timeline.append(moments)
    for env in ("queue", "inline"):
        for v in labels:
            if env in aggregate:
                TEST.assertEqual(aggregate[env][v]["sum_lower"], 0)
    same(summary["scores"], aggregate)
    same(summary["work"], costs)
    same(summary["receipts"], delayed_scores)
    same(summary["timing"], timeline)


def development(records, summary):
    verify(dev_grid(), {"recent": simple}, records, summary)
    TEST.assertEqual(len(records), 384)
    for i in range(128):
        for key in records[i]["arms"]:
            a, b, c = (records[i+j]["arms"][key] for j in [0, 128, 256])
            # With the first rule, extra latency of either size sets the same flag.
            for side in (0, 1):
                TEST.assertEqual([int(x)//3 for x in a[side]], [int(x)//3 for x in b[side]])
            TEST.assertEqual(a[2], b[2])
            same(b, c)
