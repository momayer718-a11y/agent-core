"""Independent event reconstruction. No calls to worker, policy, or empirical scoring code."""

from collections import Counter
from hashlib import sha256
from itertools import permutations, product
import json
from unittest import TestCase

T = TestCase()


def same(actual, expected):
    a, b = [json.dumps(item, sort_keys=True, separators=(",", ":")) for item in (actual, expected)]
    if a != b:
        T.assertEqual(a, b)


def checksum(value):
    return sha256(json.dumps(value, separators=(",", ":")).encode()).hexdigest()


def order(sequence, perm):
    absence = {"H": [], "A": [0], "B": [1], "C": [2], "X": [0, 1], "Y": [1, 2], "Z": [0, 2]}
    ans = ""
    for letter in "HHHH"+sequence:
        digit = sum(2**port for j, port in enumerate(perm) if j not in absence[letter])
        ans += str(digit)
    T.assertEqual(len(ans), 16)
    return ans


def development():
    return [[pair, style, 6, 12, 2, order("AHBHXHAHXHBH", perm)]
            for perm, pair, style in product(permutations((0, 1, 2)), (3, 5, 6), ("bind", "carry"))]


def known(history, status):
    estimates = [r[2]-r[1] for r in history if r[0] == status]
    return estimates[0] if estimates and min(estimates) == max(estimates) else None


FIRST = {"exact": known}


def pick(history, status, infer):
    if not history or history[0][3] == 1:
        return 0
    proposed = infer(history, status)
    speeds = sorted({r[3] for r in history})
    possible = {r[3] for r in history if r[2] == proposed}
    return int(len(speeds) < 2 or possible != {speeds[0]})


def expectation(history, status, label, rules):
    shown = [list(r) for r in history]
    if len(shown) >= 5:
        if label.endswith("_erase"):
            shown.pop(4)
        if label.endswith("_cross"):
            shown[3][0], shown[4][0] = shown[4][0], shown[3][0]
    if label == "bare":
        h = 0
    elif label == "paid":
        h = 1
    elif label == "keep":
        h = int(bool(shown))
    elif label == "any":
        h = int(bool(shown) and status == 7)
    elif label.endswith("_sticky") and 0 in [r[1] for r in shown[1:]]:
        h = 0
    else:
        h = pick(shown, status, rules[label.split("_")[0]])
    return [shown, status, h]


def rebuild(case, label, rules, sequence=None):
    pair, style, slot, period, retry, flags = case
    events, decisions, jobs, stamps = [], [], [], []
    for k in range(16):
        when = 4+period*k
        status = int(flags[k])
        visible = [row[:4] for row in events]
        if sequence is None:
            choice = expectation(visible, status, label, rules)
        else:
            choice = [visible, status, sequence[k]]
        decisions.append(choice)
        hold = choice[-1]

        selected = [j for j in range(3) if pair & 2**j]
        missing = [j for j in selected if not status & 2**j]
        deferred = style == "carry" and len(missing) == 2
        required = [] if deferred else selected
        send = when+hold+int(bool(missing) and not deferred)
        writing = send+retry if send == when else send
        finish = writing+1
        printer = when+(slot if k >= 4 else 6)
        other = printer+retry if printer == finish else printer
        used = sum(2**j for j in required)
        subtotal = sum(j+2 for j in required)
        jobs.append([1, k, when, when, 21*(k+1)])
        jobs.append([0, k, send, writing, subtotal*(k+1)])
        stamps.extend(sorted([[3, k, finish, finish, 9*(k+1)], [2, k, printer, other, 22*(k+1)]],
                             key=lambda x: x[3]))
        T.assertLess(max(finish, other)+1, when+period)
        events.append([status, hold, send-when, finish-send, finish+1-when, 1, other+1-printer, used])
    return [events, checksum(decisions), checksum([jobs, stamps])]


def block(spec, raw, rules):
    same(sorted(raw), ["arms", "case"])
    same(raw["case"], spec)
    labels = ["bare", "paid", "any", "keep"]
    labels.extend(name+suffix for name in rules for suffix in ("", "_cross", "_erase", "_sticky"))
    same(sorted(raw["arms"]), sorted(labels))
    for label in labels:
        same(raw["arms"][label], rebuild(spec, label, rules))


def changes(before, after):
    out = {}
    for i, side in enumerate("abc"):
        old = [r[i+4] for r in before]
        new = [r[i+4] for r in after]
        out[side+"_saved"] = sum(old)-sum(new)
        out[side+"_faster"] = sum(x > y for x, y in zip(old, new))
        out[side+"_slower"] = sum(x < y for x, y in zip(old, new))
    worse = any(x < y for first, last in zip(before, after)
                for x, y in zip(first[4:7], last[4:7]))
    out["gain"] = int(out["a_saved"] > 0 and not worse)
    out["harm"] = int(worse)
    out["joint"] = int(out["gain"] and out["c_saved"] > 0)
    out["transfer"] = int(out["a_saved"] > 0 > out["c_saved"])
    out["count"] = 1
    return out


def points(seq, arms):
    hold, direct, reference = (arms[name][0] for name in ("keep", "bare", "paid"))
    stats = changes(hold, seq)
    table = []
    for i, col in enumerate((4, 5, 6)):
        values = [x[col] for x in seq]
        table.append([sum(values), max(values), sum(n >= (4 if i == 0 else 2) for n in values)])
    first, singles, novel = None, [], []
    moves = [row[1] == 0 for row in seq]
    numbers = Counter({s: 0 for s in (
        "drops isolated runs unseen new_acts new_hit new_bad new_miss possible own_possible "
        "hits missed wrong own_wrong own_missed own_new_hit own_new_bad").split()})
    witnessed = set()
    reuse = False
    for i in range(4, 16):
        if moves[i] and first is None:
            first = i
        if moves[i] and not moves[i-1] and i < 15:
            if moves[i+1]:
                numbers["runs"] += 1
            else:
                singles.append(i)
                numbers["isolated"] += 1
                if seq[i][0] in witnessed:
                    reuse = True
                witnessed.add(seq[i][0])
        own = direct[i][4] < hold[i][4]
        safe = own and all(a <= b for a, b in zip(direct[i][5:7], hold[i][5:7]))
        use = moves[i]
        unseen = all(row[0] != seq[i][0] for row in seq[:i])
        for key, truth in [
                ("drops", use), ("unseen", unseen), ("possible", safe), ("own_possible", own),
                ("hits", use and safe), ("missed", not use and safe), ("wrong", use and not safe),
                ("own_wrong", use and not own), ("own_missed", not use and own),
                ("new_acts", use and unseen), ("new_hit", use and unseen and safe),
                ("new_bad", use and unseen and not safe), ("new_miss", not use and unseen and safe),
                ("own_new_hit", use and unseen and own), ("own_new_bad", use and unseen and not own)]:
            if truth:
                numbers[key] += 1
        if use and unseen:
            novel.append(i)
    stats.update(numbers)
    stats.update(acted=int(first is not None), with_single=int(bool(singles)), edge=int(moves[-1]),
                 reused=int(reuse), useful_reuse=int(reuse and stats["gain"]),
                 none=int(not numbers["possible"]), earned=changes(reference, seq)["a_saved"],
                 early_cost=changes(seq[:first], reference[:first])["a_saved"])
    return stats, [table, first, singles, novel]


def local_checks(arms, label, fn, counts):
    own = arms[label][0]
    history = [x[:4] for x in own]
    log = []
    for i in range(4, 16):
        erased = []
        for j in range(1, i):
            trial = [history[k] for k in range(i) if k != j]
            if pick(trial, history[i][0], fn) != history[i][1]:
                erased.append(j)
        inverted = [history[0]]+list(reversed(history[1:i]))
        order = int(pick(inverted, history[i][0], fn) != history[i][1])
        if order or erased:
            log.append([i, erased, order])
    counts.update(deletion_cases=int(any(x[1] for x in log)), deletion_pairs=sum(len(v[1]) for v in log),
                  deletion_points=len([v for v in log if v[1]]), order_changes=sum(v[2] for v in log))
    counts["witness"] = int(counts["useful_reuse"] and counts["deletion_pairs"] > 0)
    moments = {}
    for control in ("any", "keep", "erase", "cross", "sticky"):
        other = arms[control if control in ("any", "keep") else label+"_"+control][0]
        row = []
        for col in (1, 4, 5, 6):
            row.append(min((j for j, r in enumerate(other) if r[col] != own[j][col]), default=None))
        moments[control] = row
        counts["diff_"+control] = int(row[0] is not None)
    return [moments, log]


def verify(cases, data, calculated, rules):
    T.assertEqual(len(data), len(cases))
    out, details = {}, []
    for case, raw in zip(cases, data):
        block(case, raw, rules)
        costs, probes = {}, {}
        arms = raw["arms"]
        totals = {"habit": changes(arms["bare"][0][:4], arms["keep"][0][:4])}
        for name, (trace, _, _) in arms.items():
            totals[name], costs[name] = points(trace, arms)
            if name in rules:
                probes[name] = local_checks(arms, name, rules[name], totals[name])
        details.append([costs, probes])
        keys = ("all", case[1], "out%d" % case[2], "%s%d" % (case[1], case[2]))
        for key in keys:
            group = out.setdefault(key, {})
            for label, values in totals.items():
                group.setdefault(label, Counter()).update(values)
    same(calculated, dict(groups=out, rows=details))
