"""Post-run scoring. Nothing here is returned to the writer."""

from collections import Counter
from unittest import TestCase

T = TestCase()
LIMITS = (3, 1, 1)


def bill(rows):
    costs = [[step[i] for step in rows] for i in (4, 5, 6)]
    return [[sum(v), max(v), sum(t > cap for t in v)] for v, cap in zip(costs, LIMITS)]


def compare(base, changed):
    result = {}
    for j, side in enumerate("abc", 4):
        delta = [x[j]-y[j] for x, y in zip(base, changed)]
        result[side+"_saved"] = sum(delta)
        result[side+"_slower"] = sum(v < 0 for v in delta)
        result[side+"_faster"] = sum(v > 0 for v in delta)
    bad = any(result[s+"_slower"] for s in "abc")
    ok = not bad and result["a_saved"] > 0
    result.update(gain=int(ok), harm=int(bad), joint=int(ok and result["c_saved"] > 0),
                  transfer=int(result["a_saved"] > 0 and result["c_saved"] < 0))
    return result


def pattern(rows, keep, bare, paid):
    flags = [r[0] for r in rows]
    act = [r[1] for r in rows]
    drop = [i for i in range(4, 16) if not act[i]]
    unseen = {i for i in range(4, 16) if flags[i] not in flags[:i]}
    solo = [i for i in drop if i < 15 and act[i-1] and act[i+1]]
    chains = sum(i < 15 and act[i-1] and not act[i+1] for i in drop)
    recur = len({flags[i] for i in solo}) < len(solo)
    valid = {i for i in range(4, 16) if compare([keep[i]], [bare[i]])["gain"]}
    private = {i for i in range(4, 16) if bare[i][4] < keep[i][4]}
    used = set(drop)
    before = drop[0] if drop else 16
    scores = compare(keep, rows)
    scores.update(count=1, acted=int(bool(drop)), drops=len(drop), isolated=len(solo),
                  with_single=int(bool(solo)), runs=chains, edge=int(15 in drop),
                  reused=int(recur), useful_reuse=int(recur and scores["gain"]),
                  unseen=len(unseen), new_acts=len(unseen & used), new_hit=len(unseen & used & valid),
                  new_bad=len(unseen & (used-valid)), new_miss=len((unseen & valid)-used),
                  possible=len(valid), none=int(not valid), own_possible=len(private),
                  hits=len(valid & used), missed=len(valid-used), wrong=len(used-valid),
                  own_wrong=len(used-private), own_missed=len(private-used),
                  own_new_hit=len(unseen & used & private),
                  own_new_bad=len(unseen & (used-private)),
                  earned=sum(p[4]-x[4] for p, x in zip(paid, rows)),
                  early_cost=sum(x[4]-p[4] for x, p in zip(rows[:before], paid[:before])))
    return scores, [before if drop else None, solo, sorted(used & unseen)]


def changed_at(trial, base):
    return [next((k for k in range(16) if trial[k][col] != base[k][col]), None)
            for col in (1, 4, 5, 6)]


def challenge(rows, rule):
    log = []
    for k in range(4, 16):
        past = tuple(tuple(x[:4]) for x in rows[:k])
        flags, w = rows[k][:2]
        T.assertEqual(rule(past, flags), w)
        changes = [j for j in range(1, k) if rule(past[:j]+past[j+1:], flags) != w]
        backwards = int(rule(past[:1]+past[:0:-1], flags) != w)
        if changes or backwards:
            log.append([k, changes, backwards])
    return log


def labels(case):
    return ("all", case[1], "out"+str(case[2]), case[1]+str(case[2]))


def report(data, versions):
    output, details = {}, []
    for record in data:
        case, arms = record["case"], record["arms"]
        bare, keep, paid = [arms[key][0] for key in ("bare", "keep", "paid")]
        T.assertEqual([r[1] for r in keep], [0]+[1]*15)
        T.assertEqual([r[1] for r in bare], [0]*16)
        T.assertEqual([r[1] for r in paid], [1]*16)
        T.assertEqual(keep[1:], paid[1:])
        started = compare(bare[:4], keep[:4])
        T.assertEqual(started["gain"], 1)
        tables, costs, tests = {"habit": dict(count=1, **started)}, {}, {}
        for name, (steps, _, _) in arms.items():
            for k, current in enumerate(steps):
                T.assertEqual(current, (paid if current[1] else bare)[k])
            scores, exceptions = pattern(steps, keep, bare, paid)
            tables[name] = scores
            costs[name] = [bill(steps), *exceptions]
            if name not in versions:
                continue
            T.assertEqual(steps[:4], keep[:4])
            log = challenge(steps, versions[name])
            scores.update(deletion_cases=int(any(x[1] for x in log)),
                          deletion_points=sum(bool(x[1]) for x in log),
                          deletion_pairs=sum(len(x[1]) for x in log),
                          order_changes=sum(x[2] for x in log))
            controls = {}
            for other in ("keep", "any", "sticky", "erase", "cross"):
                alt = other if other in ("keep", "any") else name+"_"+other
                other_steps = arms[alt][0]
                where = changed_at(steps, other_steps)
                if other in ("erase", "cross"):
                    T.assertEqual(steps[:5], other_steps[:5])
                scores["diff_"+other] = int(where[0] is not None)
                controls[other] = where
            scores["witness"] = int(scores["useful_reuse"] and bool(scores["deletion_points"]))
            tests[name] = [controls, log]
        details.append([costs, tests])
        for group in labels(case):
            store = output.setdefault(group, {})
            for label, metrics in tables.items():
                store.setdefault(label, Counter()).update(metrics)
    return dict(groups=output, rows=details)
