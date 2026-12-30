"""Rebuild the second field series without importing the trial, log or policies."""

import hashlib
import itertools
import json
from collections import Counter, defaultdict
from unittest import TestCase

TEST = TestCase()
PADS = "JKL"
KINDS = ("file", "lock")
ORDERS = {"".join(word) for word in itertools.permutations(PADS)}
PAIRS = set(itertools.permutations(PADS, 2))
STATES = ("waiting", "permitted", "gap", "reported")
LASTS = ("before", "inside", "released")
VIEWS = ("all", "delay_live", "delay_gone", "delay_both")
LABELS = ("live", "fixed", "gate", "strict", "switch", "covered")
OLD = {p: "ready" for p in PADS}


def _dump(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"))


def _hash(value):
    return hashlib.sha256(_dump(value).encode()).hexdigest()


def _available(a, b, stop, end, mode):
    got_a = stop == "reported" and mode in ("all", "delay_gone")
    got_b = end != "before" and mode in ("all", "delay_live")
    seen = sorted(({a} if got_a else set()) | ({b} if got_b else set()))
    return dict(starts=sorted([a, b]), exited=[b], closed=stop == "waiting",
                arrived=seen, sent_live=int(stop == "reported"))


def _decide(a, b, stop, end, mode):
    view = _available(a, b, stop, end, mode)
    start = dict(starts=view["starts"], exited=[b])
    receipt = dict(start, arrived=view["arrived"])
    barred = dict(start, closed=view["closed"])
    info = {"fixed": {}, "live": start, "gate": barred,
            "strict": dict(barred, arrived=view["arrived"]),
            "covered": dict(receipt, sent_live=view["sent_live"]), "switch": receipt}
    # Direct enumeration from cuts and the transmission intervention.
    sees_departed = end in ("inside", "released") and mode in ("all", "delay_live")
    move = {
        "live": a, "fixed": "J",
        "gate": b if stop == "waiting" else a,
        "strict": b if stop == "waiting" and sees_departed else a,
        "covered": b if stop != "reported" and sees_departed else a,
        "switch": b if sees_departed and (mode == "delay_live" or stop != "reported") else a,
    }
    return view, info, move


def _rebuild(a, b, stop, end, tables):
    targets, projected, views = {}, {}, {}
    for mode in VIEWS:
        views[mode], info, move = _decide(a, b, stop, end, mode)
        for rule in LABELS:
            key = mode + "." + rule
            targets[key], projected[key] = move[rule], info[rule]
            canonical = _dump(info[rule])
            prior = tables[rule].setdefault(canonical, move[rule])
            TEST.assertEqual(prior, move[rule])
    scope = dict(views=views, targets=targets, version=_hash(OLD))
    return scope, projected


def _trace(scope, projected, order, failed):
    trace = [["S", scope]]
    for t, q in enumerate(order, 1):
        rows, receipts = [], []
        answer = "busy" if q in failed else "ready"
        for key, pad in sorted(scope["targets"].items()):
            uid = key + "." + str(t)
            rows.append(dict(op="predict", id=uid, tick=t, query=q, input=_hash([projected[key], q]),
                             version=_hash(OLD), proposal=OLD[q], hold=q == pad))
            receipts.append(dict(op="observe", id=uid, tick=t, outcome=answer))
        trace.extend([["Q", q], ["P", rows], ["R", answer], ["O", receipts[::-1]]])
    return trace


def _counts(trials, arm):
    leads = Counter()
    clean = hits = gains = losses = wrong = 0
    for order, failed, scope, a in trials:
        selected = scope["targets"][arm]
        hits += selected in failed
        wrong += len(failed)
        if not failed:
            clean += 1
            continue
        position = min(order.index(b) for b in failed)
        caught = selected == order[position]
        before = a == order[position]
        if caught:
            leads[position] += 1
        gains += caught and not before
        losses += before and not caught
    n = len(trials)
    early = sum(leads.values())
    missed = n - clean - early
    return dict(runs=n, clean=clean, clean_cost=clean, early=early, onsite=0, missed=missed,
                feedback_only_first=missed, gained=gains, lost=losses, saved=hits, held=n,
                remaining=wrong-hits, cost=n-hits, retained=2*n-wrong+hits, pending=0,
                unanswered=0, lead=[leads[i] for i in range(3)])


def _limits(cases):
    """Exhaust single-position choices per visible class. Modes are paired projections."""
    result = {}
    for label, extra in (("delivered", []), ("plus_sent", ["sent_live"]),
                         ("plus_gate", ["closed"]), ("all_evidence", ["sent_live", "closed"])):
        buckets = defaultdict(list)
        for order, bad, scope, a in cases:
            first = min(bad, key=order.index) if bad else None
            for data in scope["views"].values():
                allowed = ["starts", "exited", "arrived"] + extra
                visible = _dump({field: data[field] for field in allowed})
                buckets[visible].append((a, first))
        base = best = safe = changeable = gains_possible = 0
        for group in buckets.values():
            TEST.assertEqual(len({a for a, _ in group}), 1)
            base += sum(a == first for a, first in group)
            by_choice = {}
            for pad in PADS:
                lost = sum(first == a != pad for a, first in group)
                captured = sum(first == pad for a, first in group)
                by_choice[pad] = (lost, captured)
            options = [n for lost, n in by_choice.values() if not lost]
            best += max(n for _, n in by_choice.values())
            safe += max(options)
            changeable += len(options) > 1
            gains_possible += max(options) > sum(first == a for a, first in group)
        result[label] = dict(classes=len(buckets), class_switch_possible=changeable,
                             class_gain_possible=gains_possible, projections=4*len(cases),
                             base=base, best_unrestricted=best, best_no_losses=safe,
                             added_no_losses=safe-base)
    return result


def _check_twins(twins, tables):
    expected = {(k, a, b) for k in KINDS for a, b in PAIRS}
    TEST.assertEqual(len(twins), 12)
    TEST.assertEqual({(t["kind"], t["live"], t["gone"]) for t in twins}, expected)
    for twin in twins:
        a, b = twin["live"], twin["gone"]
        scope, seen = _rebuild(a, b, "waiting", "released", tables)
        good = _trace(scope, seen, a, set())
        bad = _trace(scope, seen, a, {a})
        TEST.assertEqual(good[:3], bad[:3])
        TEST.assertEqual(twin["before"] + twin["kept"], good)
        TEST.assertEqual(twin["before"] + twin["broken"], bad)


def check_moves(packet, records, scores, twins):
    setups = {(k, a, b, x, y) for k in KINDS for a, b in PAIRS for x in STATES for y in LASTS}
    TEST.assertEqual(len(records), 144)
    TEST.assertEqual({tuple(row[:5]) for row in records}, setups)
    tables = {label: {} for label in LABELS}
    samples = {kind: [] for kind in KINDS}
    for kind, a, b, stop, end, sent, group in records:
        mail = ([a] if stop == "reported" else []) + ([b] if end != "before" else [])
        TEST.assertEqual(sent, sorted(mail))
        TEST.assertEqual(len(group), 6)
        TEST.assertEqual({case[0] for case in group}, ORDERS)
        scope, seen = _rebuild(a, b, stop, end, tables)
        failed = set()
        if stop in ("gap", "reported"):
            failed.add(a)
        if kind == "file" and end == "inside":
            failed.add(b)
        for order, results, stamp in group:
            TEST.assertEqual(results, "".join("b" if p in failed else "r" for p in order))
            TEST.assertEqual(stamp, _hash(_trace(scope, seen, order, failed)))
            samples[kind].append((order, failed, scope, a))
    _check_twins(twins, tables)
    TEST.assertEqual(packet, {"old": OLD, "version": _hash(OLD), "tables": tables,
                              "old_rows": [[p, "ready"] for p in PADS] * 6})
    expected = {}
    for kind, trials in samples.items():
        TEST.assertEqual(len(trials), 432)
        expected[kind] = {mode: {rule: _counts(trials, mode + "." + rule) for rule in LABELS}
                          for mode in VIEWS}
    TEST.assertEqual(scores, expected)
    return _limits(samples["lock"] + samples["file"])
