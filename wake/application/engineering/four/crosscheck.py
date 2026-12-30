"""Reconstruct the experiment from integer stock flows and explicit intervals.

No runner, policy, history or scoring code is imported here. Data sets supply
only the schedule generator and the transfer mechanism for each independent check.
"""

import hashlib
import itertools
import json
from collections import Counter
from unittest import TestCase

T = TestCase()
SOURCES = ("L", "R")
MODES = ("all", "lag", "missing_load", "missing_pickup")


def pack(x):
    return json.dumps(x, sort_keys=True, separators=(",", ":"))


def stamp(x):
    return hashlib.sha256(pack(x).encode()).hexdigest()


def same(x, y):
    # Distinguish integers from booleans, and reject extra fields or rows.
    if pack(x) != pack(y):
        T.assertEqual(pack(x), pack(y))


def boundary(data):
    examples = {"in_buffer": (False, False, False), "flushed": (True, True, True),
                "read_only": (True, False, False), "committed": (True, True, False),
                "normal": (True, True, True)}
    cases = [dict(size=n, cut=k, write_returned=True, reader_got_bytes=a, committed=b, ack=c)
             for n in (1, 257) for k, (a, b, c) in examples.items()]
    expectations = [dict(size=n, would_block=True, after_drain=True, read_back=True) for n in (1, 257)]
    same(data, {"cuts": cases, "pressure": expectations})


def development():
    for mechanic in ["queue", "slots"]:
        for owner in range(2):
            for shadow in ["1101101111", "1001101111", "1101001111", "1111111111"]:
                for fill in ["2222222222", "2022022222", "1111111111"]:
                    for rule in ["direct", "both", "either", "outside"]:
                        for dry in [False, True]:
                            yield dict(base_offers=fill, capacity=2, demand="1101101111",
                                       first=owner, gate=rule, kind=mechanic, local=shadow,
                                       offers=fill[0:5]+"00000" if dry else fill, stop=dry)


def _direct(case, removed):
    request, local, restock = case["demand"], case["local"], case["offers"]
    empty = "0" * len(request)
    collected, filled = [], []
    for line in range(3):
        moves, ingoing = "", ""
        if line in removed:
            collected.append(empty)
            filled.append(empty)
            continue
        level = 2
        traffic = local if line == 1-case["first"] else request
        for wanted, jobs in zip(traffic, restock):
            out = min(int(wanted), level)
            amount = min(2 - level + out, int(jobs))
            level += amount - out
            moves += str(out)
            ingoing += str(amount)
        collected.append(moves)
        filled.append(ingoing)
    output = ""
    for i, d in enumerate(request):
        a, b, c = [int(w[i]) for w in collected]
        available = {"direct": (a, b)[case["first"]], "both": min(a, b),
                     "either": max(a, b), "outside": c}
        output += str(int(d)*available[case["gate"]])
    return collected + collected + filled + [output]


def _observations(case, words, swap, mode, until):
    x, y = words[6:8]
    if swap:
        x, y = y, x
    inside, external = [], []
    for k in range(until-1):
        at = k+1
        if mode != "missing_load" or at % 2 != 0:
            inside.append([at, at, int(case["offers"][k]), int(x[k]), int(y[k])])
        if mode == "missing_pickup" and at in [2, 5]:
            continue
        known = at + 3 * int(mode == "lag")
        if known < until:
            external.append([at, known, int(words[-1][k])])
    return {"loads": inside, "outside": external}


def _compute(view, policy):
    out = {t: value for t, _, value in view["outside"]}
    stats = dict(point=[], span=[], last=[], most=[])
    for index in (3, 4):
        values = {entry[0]: entry[index] for entry in view["loads"]}
        point = span = 0
        for rec in view["loads"]:
            if rec[index] >= rec[2]:
                continue
            end = rec[0]
            for start in range(1, end + 1):
                times = range(start, end + 1)
                lower = sum(out.get(t, 0) for t in times)
                upper = sum(values.get(t, policy["max_offer"]) for t in times)
                span = max(span, lower-upper)
                if start == end:
                    point = max(point, lower-upper)
        stats["point"].append(point)
        stats["span"].append(span)
        stats["most"].append(sum(values.values()))
        stats["last"].append(max((t for t, v in values.items() if v), default=0))
    names = policy["names"]
    pick = {"fixed": min(names)}
    for method in ["most", "last"]:
        pick[method] = names[int(stats[method][0] < stats[method][1])]
    for method, (metric, budget) in policy["rules"].items():
        pick[method] = sorted(n for n, v in zip(names, stats[metric]) if v <= budget)
    return dict(limits=stats, pick=pick)


def _track(case, facts, policy):
    sequence, paths, visible = [], {}, {}
    for until in range(1, len(case["demand"])+2):
        views, responses = {}, {}
        for naming, mode in itertools.product(["plain", "swap"], MODES):
            tag = naming+"."+mode
            seen = _observations(case, facts, naming == "swap", mode, until)
            views[tag] = seen
            result = _compute(seen, policy)
            responses[tag] = result
            for k, v in result["pick"].items():
                text = "".join(v)
                code = {0: "-", 2: "*"}.get(len(text), text)
                group = paths.setdefault(tag, {})
                group[k] = group.get(k, "") + code
            if any(a != b for _, _, _, a, b in seen["loads"]):
                visible.setdefault(tag, until-1)
        sequence.append([until, stamp(views), responses])
    return paths, visible, stamp(sequence)


def _distinct(x, y):
    return next((k+1 for k in range(len(x)) if x[k] != y[k]), None)


def _exposure(copies):
    differences = [set(i for i in range(len(base)) if base[i] != obj[-1][i])
                   for base in [copies[0][-1]] for obj in copies[1:]]
    individual = [n for n in range(2) if differences[n]]
    if len(individual) == 2:
        return "both"
    if individual:
        return SOURCES[individual[0]]
    return "joint" if differences[2] else "none"


def _history(sequence):
    possible = {"*", "-"} | set(sequence)
    singles = [(i, c) for i, c in enumerate(sequence, 1) if c not in "*-"]
    start, label = singles[0] if singles else (None, None)
    end = sequence.index("-")+1 if "-" in sequence else None
    high = (start or end or len(sequence)+1) - 1
    low = (end or len(sequence)+1) - 1
    T.assertTrue(len(possible) <= 3)
    T.assertEqual(sequence, "*" * high + (label or "") * (low-high) + "-" * (len(sequence)-low))
    return start, label, end


def _grade(case, measured, policy, database):
    wires, diffs, digest = _track(case, measured[0], policy)
    who = _exposure(measured)
    truth = measured[0]
    a, b = _distinct(*truth[0:2]), _distinct(*truth[6:8])
    demand = {t for t, c in enumerate(case["demand"], 1) if c == "1"}
    good = {t for t, c in enumerate(truth[-1], 1) if c == "1"}
    T.assertTrue(good <= demand)
    wrong = demand-good
    tip = min(wrong, default=None)
    item = dict(effect=who, T=tip, physical=a, loads=b, views={})
    for label, series in wires.items():
        naming, mode = label.split(".")
        order = policy["names"][::1 if naming == "plain" else -1]
        correct = dict(zip(SOURCES, order)).get(who)
        for_rule = {}
        for r in policy["rules"]:
            path = series[r]
            first, initial, lost = _history(path)
            guess = path[tip-1] if tip else None
            gap = tip-first if tip and first else None
            for_rule[r] = [first, initial, lost, guess, gap]
            held = {t for t in demand if path[t-1] in order}
            key = (case["kind"], case["gate"], mode, r)
            database.setdefault(key, []).append(dict(
                correct=correct, guess=guess, tip=tip, gap=gap, first=first, initial=initial,
                lost=lost, last=series["last"][tip-1] if tip else None,
                most=series["most"][tip-1] if tip else None, fixed=min(order), final=path[-1],
                req=len(demand), correct_count=len(good), wrong=len(wrong), held=len(held),
                cost=len(held & good), saved=len(held & wrong), raw=a, load=b, saw=diffs.get(label)))
        item["views"][label] = [diffs.get(label), for_rule]
    return item, wires, digest


def _aggregate(group):
    dirty = [x for x in group if x["tip"]]
    firsts = [x for x in group if x["first"]]
    closed = [x for x in dirty if x["guess"] not in "*-"]
    left = [x for x in closed if x["guess"] == x["correct"]]
    other = [x for x in closed if x["guess"] != x["correct"]]
    final = [x for x in group if x["final"] not in "*-"]
    result = dict(
        runs=len(group), clean=len(group)-len(dirty), dirty=len(dirty),
        first_right=sum(x["initial"] == x["correct"] for x in firsts),
        first_wrong=sum(x["initial"] != x["correct"] for x in firsts),
        never_unique=len(group)-len(firsts), overturned=sum(bool(x["lost"]) for x in firsts),
        at_t_right=len(left), at_t_wrong=len(other),
        at_t_open=sum(x["guess"] == "*" for x in dirty),
        at_t_lost=sum(x["guess"] == "-" for x in dirty),
        at_t_unreported=len(dirty)-len(closed),
        lead_right=dict(Counter(str(x["gap"]) for x in left)),
        lead_wrong=dict(Counter(str(x["gap"]) for x in other)),
        late_first=sum(x["first"] > x["tip"] for x in dirty if x["first"]),
        lost_by_t=sum(x["lost"] <= x["tip"] for x in dirty if x["lost"] and x["first"]),
        known_clean_holds=sum(x["cost"] for x in group if not x["tip"]),
        final_right=sum(x["correct"] == x["final"] for x in final),
        final_wrong=sum(x["correct"] != x["final"] for x in final),
        final_open=sum(x["final"] == "*" for x in group),
        final_lost=sum(x["final"] == "-" for x in group),
        requests=sum(x["req"] for x in group), correct=sum(x["correct_count"] for x in group),
        wrong=sum(x["wrong"] for x in group), held=sum(x["held"] for x in group),
        saved=sum(x["saved"] for x in group), cost=sum(x["cost"] for x in group),
        retained=sum(x["correct_count"]-x["cost"] for x in group),
        residual=sum(x["wrong"]-x["saved"] for x in group), pending=0, unanswered=0,
        actual_same=sum(not x["raw"] for x in group), loads_same=sum(not x["load"] for x in group),
        all_visible_same=sum(not x["saw"] for x in group),
        unseen_difference=sum(bool(x["load"]) and not x["saw"] for x in group))
    for k in ("last", "most", "fixed"):
        successes = sum(x[k] == x["correct"] for x in closed)
        result[k+"_right"] = successes
        result[k+"_wrong"] = len(closed)-successes
    return result


def audit(policy, cases, ledger, times, scores, model):
    T.assertEqual(len(ledger), len(cases))
    T.assertEqual(len(times), len(cases))
    group = {}
    for case, trial, observed in zip(cases, ledger, times):
        same(trial["case"], case)
        copies = [model(case, s) for s in [set(), {0}, {1}, {0, 1}]]
        same(trial["traces"], copies)
        item, wire, seal = _grade(case, copies, policy, group)
        same(observed, item)
        same(trial, {"case": case, "traces": copies, "paths": wire, "seal": seal})
    result = {}
    for (kind, gate, mode, rule), entries in group.items():
        record = _aggregate(entries)
        same(scores[kind][gate][mode][rule], record)
        result.setdefault(kind, {}).setdefault(gate, {}).setdefault(mode, {})[rule] = record
    same(scores, result)


def check_development(policy, ledger, times, scores):
    same(policy, dict(old=1, names=["A", "B"], capacity=2, max_offer=2,
                      rules={"single": ["point", 0], "all_spans": ["span", 0]},
                      calibration={"queue": [1]*4, "slots": [1]*4}))
    worlds = list(development())
    T.assertEqual(len(worlds), 384)
    audit(policy, worlds, ledger, times, scores, _direct)
    same(scores["queue"], scores["slots"])
    twins = {}
    index = {pack(r["case"]): i for i, r in enumerate(ledger)}
    for device in ("queue", "slots"):
        paired, swapped, at_error = [], [], []
        for i, row in enumerate(ledger):
            case = row["case"]
            if case["kind"] != device or case["gate"] != "direct":
                continue
            j = index[pack(case | {"gate": "outside"})]
            same(row["traces"][0], ledger[j]["traces"][0])
            same(row["seal"], ledger[j]["seal"])
            T.assertIn(times[i]["effect"], SOURCES)
            T.assertEqual(times[j]["effect"], "none")
            T.assertEqual(times[i]["T"], times[j]["T"])
            paired.append([i, j])
            if times[i]["T"] and times[i]["views"]["plain.all"][1]["all_spans"][3] in policy["names"]:
                at_error.append([i, j])
            if case["first"] == 0 and case["demand"] == case["local"]:
                k = index[pack(case | {"first": 1})]
                same(row["traces"][0], ledger[k]["traces"][0])
                same(row["seal"], ledger[k]["seal"])
                T.assertEqual((times[i]["effect"], times[k]["effect"]), ("L", "R"))
                swapped.append([i, k])
        twins[device] = {"external": paired, "synchronous": swapped, "choice_before_T": at_error}
    return twins
