"""Score hidden truth only after all decisions are complete."""

from collections import Counter, defaultdict
import json
from pathlib import Path

import press
from records import read, table
from watch import METHODS


FIELDS = ("runs jobs clean wrong correct error_runs cause0 cause1 cause2 cause3 "
          "pre right wrong_line partial undecided conflict queue_picks queue_right "
          "unique_queue opposite_queue queue_tie first_any first_wrong withdrawn "
          "lead_total spare same notyet erased later unseen seen "
          "uniform2 recent2 most2 holds false_stop keep saved left clean_stop clean_touched "
          "stop_first routed_stop routed_spare right_no_stop "
          "job_picks job_right job_wrong job_partial missing_choice").split()


def changed(s1, s2):
    return next((t for t, (a, b) in enumerate(zip(s1, s2, strict=True)) if a != b), None)


def pick(ch):
    return {"a": 1, "b": 2}.get(ch.lower(), 0)


def rename(value, flip):
    return 3 - value if flip and value in (1, 2) else value


def facts(case, kind, limit):
    n = len(case["word"])
    requests = [i for i, q in enumerate(case["word"]) if q != "."]
    errors = [t for t in requests if int(case["outside"][t], 16) > t + limit]
    t = errors[0] if errors else None
    x, y = (press.calendar(case[q], 2*n+3) for q in "xy")
    a, b = (press.calendar(case[q], 2*n+3, kind) for q in "xy")
    # With identical starts the line with fewer completions has more uncompleted work.
    busy = 0
    if t is not None:
        diff = x[:t].count("1") - y[:t].count("1")
        busy = 1 if diff < 0 else (2 if diff > 0 else 0)
    return (requests, errors, t, list(map(int, case["cause"])), busy,
            changed(x, y), changed(a, b), [j for j in range(n) if a[j] != b[j]])


def reason(t, done, release, accessible):
    if t is None:
        return "-"
    if done is None:
        return "same"
    if done >= t:
        return "notyet"
    if release is None:
        return "erased"
    if release >= t:
        return "later"
    return "seen" if accessible is not None and accessible <= t else "unseen"


def first_readout(code):
    when = next((j for j, c in enumerate(code) if pick(c)), None)
    if when is None:
        return None, None
    lost = next((j for j in range(when+1, len(code)) if pick(code[j]) != pick(code[when])), None)
    return when, lost


def tie_points(code, truth):
    side = pick(code)
    return int(not side) if not side else 2 * int(side == truth)


def tally(c, code, pre, jobs, errors, causes, t, q, why, when, lost):
    wrong = len(errors)
    c["runs"] += 1
    c["jobs"] += len(jobs)
    c["correct"] += len(jobs) - wrong
    c["wrong"] += wrong
    c["first_any"] += int(when is not None)
    c["withdrawn"] += int(lost is not None)
    false = saved = 0
    for j in jobs:
        side = pick(code[j])
        if side:
            c["job_picks"] += 1
            c["job_right"] += int(side == causes[j])
            c["job_wrong"] += int(not (side & causes[j]))
            c["job_partial"] += int(causes[j] == 3)
        if code[j].isupper():
            if j in errors:
                saved += 1
            else:
                false += 1
    c["holds"] += saved + false
    c["false_stop"] += false
    c["keep"] += len(jobs) - wrong - false
    c["saved"] += saved
    c["left"] += wrong - saved
    if t is None:
        c["clean"] += 1
        c["clean_stop"] += false
        c["clean_touched"] += int(bool(false))
        return
    c["error_runs"] += 1
    c[why] += 1
    truth = causes[t]
    c["cause" + str(truth)] += 1
    c["queue_tie"] += int(not q)
    c["unique_queue"] += int(truth in (1, 2) and q == truth)
    c["opposite_queue"] += int(truth in (1, 2) and q and q != truth)
    if when is not None and when <= t:
        c["first_wrong"] += int(not (pick(code[when]) & truth))
    side = pick(code[t])
    if not side:
        c["missing_choice"] += 1
        c["conflict" if code[t] == "!" else "undecided"] += 1
        return
    c["pre"] += 1
    c["wrong_line"] += int(not (side & truth))
    c["partial"] += int(truth == 3)
    if q:
        c["queue_picks"] += 1
        c["queue_right"] += int(q == side)
    if truth in (1, 2):
        c["uniform2"] += 1
        c["recent2"] += tie_points(pre["recent"][t], truth)
        c["most2"] += tie_points(pre["most"][t], truth)
    stop = code[t].isupper()
    c["stop_first"] += int(stop)
    if side == truth:
        c["right"] += 1
        c["routed_stop"] += int(stop)
        c["right_no_stop"] += int(not stop)
        c["routed_spare"] += int(stop and t > 0 and code[t-1] == code[t])
        start = t
        while start and pick(code[start-1]) == side:
            start -= 1
        c["lead_total"] += t - start
        c["spare"] += int(t > start)
        c["lead" + str(t-start)] += 1


def mark(value):
    return "-" if value is None else value


def evaluate(data, stage, added=()):
    model = json.loads(Path("frozen.json").read_bytes())
    cases = list(read(data[stage + "_work.csv"]))
    methods = METHODS + tuple(added)
    size = len(cases[0]["word"])
    results = {}
    scores = defaultdict(Counter)
    for kind in press.RETURNS:
        tag = stage + "_" + kind
        clocks = []
        base = [facts(c, kind, model[kind]["deadline"]) for c in cases]
        streams = [read(data[tag + suffix]) for suffix in ("_wire.csv", "_pre.csv")]
        for i, (row, pre) in enumerate(zip(*streams, strict=True)):
            if row["run"] != pre["run"] or int(row["run"]) != i:
                raise ValueError("unaligned rows")
            k = int(row["case"])
            flip = row["names"] == "yx"
            mode = row["mode"]
            jobs, errors, t, impact, busy, finish, released, differences = base[k]
            causes = [rename(v, flip) for v in impact]
            q = rename(busy, flip)
            arrived = next((x+1+2*(mode == "d") for x in differences
                            if not (x == 2 and mode == "g") and x+2*(mode == "d") < size), None)
            skew = next((j+1 for j in range(size) if row["wire"][5*j+3] != row["wire"][5*j+4]), None)
            category = reason(t, finish, released, arrived)
            timing = dict(run=i, T=mark(t), cause="-" if t is None else causes[t],
                          queue="-" if t is None else q, D=mark(finish), R=mark(released),
                          usable=mark(arrived), observed=mark(skew), why=category)
            for method in methods:
                code = pre[method]
                when, lost = first_readout(code)
                timing[method] = mark(when)
                timing[method + "_lost"] = mark(lost)
                tally(scores[kind, cases[k]["gate"], mode, method], code, pre, jobs, errors,
                      causes, t, q, category, when, lost)
            clocks.append(timing)
        results[tag + "_timing.csv"] = table(clocks)
    cols = FIELDS + [f"lead{i}" for i in range(size)]
    results[stage + "_scores.csv"] = table(
        dict(kind=a, gate=b, mode=c, method=d, **{k: counts[k] for k in cols})
        for (a, b, c, d), counts in sorted(scores.items()))
    return results
