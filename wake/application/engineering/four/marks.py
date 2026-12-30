"""Prospective time boundaries, paired controls and the cost of shadow holds."""

from collections import Counter
from unittest import TestCase

from narrowing import history

CHECK = TestCase()
BASELINES = ("last", "most", "fixed")
KEYS = """runs clean dirty first_right first_wrong never_unique overturned
          at_t_right at_t_wrong at_t_open at_t_lost at_t_unreported
          late_first lost_by_t known_clean_holds final_right final_wrong final_open final_lost
          requests correct wrong held saved cost retained residual pending unanswered
          last_right last_wrong most_right most_wrong fixed_right fixed_wrong
          all_visible_same actual_same loads_same unseen_difference""".split()


def difference(a, b):
    return next((t for t, (x, y) in enumerate(zip(a, b), 1) if x != y), None)


def effect(traces):
    original, left, right, joint = (r[-1] for r in traces)
    if original != left:
        return "both" if original != right else "L"
    if original != right:
        return "R"
    return "joint" if original != joint else "none"


def _new():
    return dict.fromkeys(KEYS, 0) | {"lead_right": Counter(), "lead_wrong": Counter()}


def _trajectory(path, names):
    entries = {"*": names, "-": []} | {name: [name] for name in names}
    return history([{"before": t, "sources": entries[x]} for t, x in enumerate(path, 1)])


def _judge(char, wanted):
    if char == "*":
        return "open"
    if char == "-":
        return "lost"
    return "right" if char == wanted else "wrong"


def _score(count, path, target, full, answer, demand, first_wrong, delta, loads, seen):
    h = _trajectory(path, target["names"])
    comes = h["first"]
    person = target["affected"]
    count["runs"] += 1
    count["clean" if first_wrong is None else "dirty"] += 1
    count["actual_same"] += delta is None
    count["loads_same"] += loads is None
    count["all_visible_same"] += seen is None
    count["unseen_difference"] += loads is not None and seen is None
    if comes is None:
        count["never_unique"] += 1
    else:
        count["first_" + _judge(h["source"], person)] += 1
        count["overturned"] += h["lost"] is not None
    count["final_" + _judge(path[-1], person)] += 1
    mark = gap = None
    if first_wrong is not None:
        idx = first_wrong - 1
        mark = path[idx]
        judgement = _judge(mark, person)
        count["at_t_" + judgement] += 1
        if comes is not None:
            gap = first_wrong - comes
            count["late_first"] += gap < 0
            count["lost_by_t"] += h["lost"] is not None and h["lost"] <= first_wrong
        if mark in target["names"]:
            CHECK.assertGreaterEqual(gap, 0)
            count["lead_" + judgement][str(gap)] += 1
            for key in BASELINES:
                count[key + "_" + _judge(full[key][idx], person)] += 1
        else:
            count["at_t_unreported"] += 1
    for tick, (d, x) in enumerate(zip(demand, answer)):
        if d != "1":
            continue
        held = path[tick] in target["names"]
        count["requests"] += 1
        count["held"] += held
        if x == "0":
            count["wrong"] += 1
            count["saved" if held else "residual"] += 1
        else:
            count["correct"] += 1
            count["cost" if held else "retained"] += 1
            count["known_clean_holds"] += held and first_wrong is None
    return [comes, h["source"], h["lost"], mark, gap]


def score(ledger, policy, projection):
    CHECK.assertEqual(policy["old"], 1)
    totals, timeline = {}, []
    for entry in ledger:
        case = entry["case"]
        trace = entry["traces"][0]
        kind, gate, demand = case["kind"], case["gate"], case["demand"]
        count_by_mode = totals.setdefault(kind, {}).setdefault(gate, {})
        choice = effect(entry["traces"])
        delta = difference(trace[0], trace[1])
        loads = difference(trace[6], trace[7])
        answer = trace[-1]
        CHECK.assertEqual(len(answer), len(demand))
        CHECK.assertTrue(set(answer) <= set("01"))
        t = next((i for i, (q, x) in enumerate(zip(demand, answer), 1)
                  if q == "1" and int(x) != policy["old"]), None)
        rows = [[i, int(x), int(case["offers"][i-1]), int(trace[6][i-1]), int(trace[7][i-1])]
                for i, x in enumerate(answer, 1)]
        final_views = projection(rows, len(rows)+1)
        item = {"effect": choice, "T": t, "physical": delta, "loads": loads, "views": {}}
        for view, paths in entry["paths"].items():
            naming, mode = view.split(".")
            names = policy["names"]
            translated = names if naming == "plain" else names[::-1]
            wanted = {"L": translated[0], "R": translated[1]}.get(choice)
            first_seen = min((seen for _, seen, _, a, b in final_views[view]["loads"] if a != b),
                             default=None)
            results = {}
            for rule in policy["rules"]:
                group = count_by_mode.setdefault(mode, {}).setdefault(rule, _new())
                CHECK.assertEqual(len(paths[rule]), len(answer)+1)
                target = {"names": names, "affected": wanted}
                results[rule] = _score(group, paths[rule], target, paths, answer,
                                       demand, t, delta, loads, first_seen)
            item["views"][view] = [first_seen, results]
        timeline.append(item)
    for groups in totals.values():
        for cases_by_mode in groups.values():
            for rules in cases_by_mode.values():
                for c in rules.values():
                    CHECK.assertEqual(c["dirty"], c["at_t_right"] + c["at_t_wrong"]
                                      + c["at_t_open"] + c["at_t_lost"])
                    CHECK.assertEqual(c["requests"], c["correct"]+c["wrong"])
                    CHECK.assertEqual(c["held"], c["saved"]+c["cost"])
                    for other in BASELINES:
                        CHECK.assertEqual(c[other+"_right"] + c[other+"_wrong"],
                                          c["at_t_right"]+c["at_t_wrong"])
    return timeline, totals
