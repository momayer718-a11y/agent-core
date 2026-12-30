"""Separate accounting from the public tapes. Do not import the live scorer."""

from collections import Counter, defaultdict
import csv
from fractions import Fraction
from io import StringIO

from audit_history import ARMS, inventory, observed, records, require


def check_values(row, expected, context):
    for key, v in expected.items():
        require(row[key] == str(v), (context, key, row[key], v))


def costs(work, held):
    # Locations are request offsets. The prior decision has the same index.
    positive = {i for i, x in enumerate(work) if x.startswith("11")}
    negative = {i for i, x in enumerate(work) if x.startswith("10")}
    return {"catch": len(negative & held), "waste": len(positive & held),
            "miss": len(negative - held), "keep": len(positive - held)}


def classify(chosen, effect):
    return dict(abstain=int(chosen == "-"), right=int(chosen == effect != "-"),
                wrong=int(chosen != "-" and chosen != effect),
                fixed_right=int(chosen != "-" and effect == "a"))


def continuous(indices, cut):
    if cut not in indices:
        return 0
    gap = max(set(range(cut)) - indices, default=-1)
    return cut - gap


def decision_score(path, j, work, cut, effect, has_error):
    replies = [note[-1][j] for note in path]
    names = {i: k.lower() for i, k in enumerate(replies) if k.lower() in ("a", "b")}
    holds = {i for i, k in enumerate(replies) if k in ("A", "B")}
    correct = {i for i in names if names[i] == effect}
    first = min(names, default=-1)
    change = {i for i in names if names[i] != names[first]}
    gone = set(range(first + 1, len(replies))) - names.keys() if names else set()
    report = dict(call=replies[cut], at_T=int(has_error and cut in holds))
    report.update(classify(replies[cut].lower(), effect))
    report.update(costs(work, holds))
    sets = (names.keys(), correct, names.keys() - correct, change, gone)
    for field, places in zip(("first", "first_right", "first_wrong", "switch", "retract"), sets):
        report[field] = min(places) + 47 if places else ""
    report["lead"] = (continuous(correct, cut) if has_error else 0) or ""
    return report


def risk_score(tape, j, work, cut, effect, has_error):
    holds = {i for i, r in enumerate(tape) if r[2][j] == "1"}
    vals, excluded, advice = tape[cut]
    parts = vals.split(".")
    chosen = advice[3] if j == 2 else parts[-1][0].lower()
    bits = int(parts[1]) | int(parts[2])
    viable = bits & ~int(excluded) if j == 2 else bits
    at_t = int(has_error and cut in holds)
    row = dict(at_T=at_t, added_unnamed=int(at_t and parts[-1][0] == "-"),
               first=min(holds) + 47 if holds else "",
               lead=continuous(holds, cut) if has_error else 0,
               pruned=int(bits != viable), empty=int(not viable))
    row.update(classify(chosen, effect))
    row.update(costs(work, holds))
    return row


def check_case(c, work, path, rules, cut, error):
    k = 47 + cut
    diff = [i + 48 for i, r in enumerate(work) if r[3] != r[4]]
    received = [observed(c["report"], e) for e in diff]
    times = [s for s in received if s is not None and s < len(work) + 48]
    pivot = path[cut]
    a, b = int(pivot[1]), int(pivot[2])
    feasible = [(name, law) for name, mask in zip("ab", (a, b))
                for i, law in enumerate(rules) if mask & (2 ** i)]
    kind = ("empty" if not feasible else "one" if len(feasible) == 1
            else "both" if len(set(k for k, _ in feasible)) == 2 else "several")
    law = ("t" if c["world"] == "belt" else "m") + c["distance"]
    stats = {"cutoff": k, "T": k + 1 if error else "", "diff": min(diff, default=""),
             "visible": min(times, default=""), "served": sum(r[1] == "1" for r in work),
             "denied": sum(r[:2] == "10" for r in work), "pivot": ".".join(pivot),
             "kind": kind, "law": feasible[0][1] if kind == "one" else "-",
             "identified": int(feasible == [(c["effect"], law)]),
             "missing": len(work) // 4 if c["report"] == "hole" else 0,
             "pending": 4 if c["report"] == "lag" else 0}
    check_values(c, stats, c["id"])
    return "same" if not diff or min(diff) > k else "unseen" if not times or min(times) > k else "observed"


def overall(groups, data, prefix, method):
    summary_rows = records(data, prefix + "_summary")
    for r in summary_rows:
        if r["factor"] != "all":
            continue
        key = r["world"], r["link"], r["part"], r[method]
        require(key in groups, ("unknown summary row", key))
        check_values(r, groups.pop(key), (prefix, key))
    require(not groups, "missing summary row")


def outcomes(data, arm):
    cases, flows, tapes, rules = inventory(data, arm)
    scores = records(data, arm + "_scores")
    risk = records(data, "risk") if arm == "sweep" else iter(())
    parsed = [[tuple(s.split("|")) for s in tape] for tape in tapes]
    series = [[r[0].split(".") for r in tape] for tape in parsed]
    groups, costs_by = defaultdict(Counter), defaultdict(Counter)
    totals = Counter()
    for c in cases:
        context = arm, c["id"]
        work = flows[int(c["flow"])]
        raw = parsed[int(c["tape"])]
        path = series[int(c["tape"])]
        require(len(path) == len(work) + 1, (context, "number of replies"))
        cut = next((i for i, x in enumerate(work) if x[:2] == "10"), len(work))
        error = cut < len(work)
        split = check_case(c, work, path, rules, cut, error)
        main = c["world"], c["link"], "error" if error else "quiet"
        totals["failed_runs" if error else "quiet_runs"] += 1
        totals["closes"] += len(path)
        totals["requested"] += sum(x[0] == "1" for x in work)
        for j, policy in enumerate(("exact", "quick", "positive", "last", "many")):
            row = next(scores)
            require((row["id"], row["policy"]) == (c["id"], policy), (context, policy))
            result = decision_score(path, j, work, cut, c["effect"], error)
            check_values(row, result, (context, policy))
            bucket = groups[main + (policy,)]
            bucket["n"] += 1
            for name, value in result.items():
                if name in ("first_wrong", "first_right", "switch", "retract"):
                    bucket["any_" + name.removeprefix("first_")] += int(value != "" and value <= cut + 47)
                elif name == "lead":
                    bucket["leads"] += int(bool(value))
                    bucket["ticks"] += value or 0
                elif name not in ("first", "call"):
                    bucket[name] += value
            if j == 0:
                for category in "empty both several one same observed unseen".split():
                    bucket[category] += int(category in (split, c["kind"]))
                bucket["physical"] += int(c["identified"])
        if arm != "sweep":
            continue
        if c["link"] != "reserve":
            pos = "ab".index(c["lead"]) + 1
            code = ("t" if c["world"] == "belt" else "m") + c["distance"]
            bit = 2 ** rules.index(code)
            for r, note in zip(raw, path):
                require(int(note[pos]) & bit and not int(r[1]) & bit, (context, "truth lost"))
                require(r[2][1] == r[2][2], (context, "extra filtered warning"))
        for j, policy in enumerate(("gate", "agree", "viable")):
            row = next(risk)
            require((row["id"], row["method"]) == (c["id"], policy), "risk order")
            report = risk_score(raw, j, work, cut, c["effect"], error)
            check_values(row, report, (context, policy))
            bucket = costs_by[main + (policy,)]
            bucket["n"] += 1
            bucket.update({k: v for k, v in report.items() if k != "first"})
            weight = Fraction(report["catch"] + report["waste"],
                              sum(x[0] == "1" for x in work))
            bucket["random_T"] += weight * int(error)
            bucket["random_catch"] += weight * (report["catch"] + report["miss"])
    require(next(scores, None) is None and next(risk, None) is None, "extra scores")
    overall(groups, data, arm, "policy")
    if arm == "sweep":
        overall(costs_by, data, "risk", "method")
        twins(data, cases, flows, tapes)
    return [arm, len(cases), len(flows), len(tapes), totals["closes"], totals["requested"],
            totals["failed_runs"], totals["quiet_runs"], len(cases) * 5,
            len(cases) * (3 if arm == "sweep" else 0)]


def twins(data, cases, flows, tapes):
    used, flags = set(), Counter()
    for row in records(data, "capacity_pairs"):
        triple = [cases[int(row[k])] for k in ("direct", "bypass", "reserve")]
        base, copy, rival = triple
        require([c["link"] for c in triple] == ["direct", "bypass", "reserve"], "outlet")
        for key in ("world", "distance", "gap", "wait", "rush", "drive", "neighbor", "lead", "report"):
            require(len({c[key] for c in triple}) == 1, "unmatched triple")
        used.update(c["id"] for c in triple)
        left, middle, right = [flows[int(c["flow"])] for c in triple]
        a1, a2, a3 = [tapes[int(c["tape"])] for c in triple]
        require(left == middle and a1 == a2, "hidden outlet mismatch")
        cut = int(base["cutoff"]) - 47
        require(a1[:cut + 1] == a3[:cut + 1] and left[:cut] == right[:cut], "premature split")
        warning = a1[cut].split("|")[2][:3]
        check_values(row, {"same_until": cut + 47, "T_direct": base["T"],
                           "reserve_output_at_T": "1" if base["T"] else "",
                           "shared_warning": warning}, base["id"])
        if base["T"]:
            require(left[cut][:2] == "10" and right[cut][:2] == "11", "same next result")
            flags[warning] += 1
    require(len(used) == len(cases) and flags == {"000": 832, "011": 1296, "111": 752},
            "paired first conflict")


def audit(data):
    f = StringIO(newline="")
    out = csv.writer(f, lineterminator="\n")
    out.writerow("reader cases flows tapes closes requested failed_runs quiet_runs calls guards".split())
    for arm in ARMS:
        out.writerow(outcomes(data, arm))
    return f.getvalue()
