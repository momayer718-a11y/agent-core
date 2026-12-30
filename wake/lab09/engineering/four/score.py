"""Per-view timing and cost. No request changes the input stream or an answer."""

from collections import Counter, defaultdict
from csv import DictReader
from functools import lru_cache
from io import StringIO

from experiment import pretty, tab
from reader import SYMBOLS

METHODS = ("local", "four", "single", "open", "calibrated", "literal", "known",
           "backfill", "last", "most")
COLUMNS = ("runs clean dirty target hit wrong double neither mixed conflict matched2 "
           "zero lead by_U both_free unsplit split_late ever_pick ever_wrong retracted "
           "queries unanswered original_errors held cost kept saved missed clean_cost").split()
REASONS = ("no_divergence not_yet no_external no_marker omitted late clock unresolved hit").split()


def state(mask):
    if not mask:
        return "C"
    if mask in (1, 2, 16):
        return {1: "A", 2: "B", 16: "N"}[mask]
    return "D" if not mask & ~12 else "?"


@lru_cache(maxsize=32768)
def decode(seq, selector=31, twins=False):
    return "".join(state((v & selector) | (16 if twins and v & 3 else 0))
                   for v in map(SYMBOLS.index, seq))


def decisions(row):
    clocks = row["clocks"]
    local = decode(row["local"])
    fixed = "".join(act if all(d in "124" for d in clocks[4*k:4*k+4]) else "?"
                    for k, act in enumerate(local))
    return {"local": local, "four": decode(row["local"], 15), "single": decode(row["local"], 3),
            "open": decode(row["local"], twins=True), "calibrated": fixed,
            **{key: decode(row[key]) for key in METHODS[5:]}}


def view(world):
    target = ("N", "A", "B", "D")[int("1" in world["effectA"])+2*int("1" in world["effectB"])]
    errors = {i for i, (x, y) in enumerate(zip(world["M"], world["Y"], strict=True), 1) if x != y}
    starts = [min(errors, default=0)]
    starts.extend(min((t for t in errors if t % 4 == j), default=0) for j in range(4))
    assert starts[0] == int(world["U"])
    return target, errors, starts


@lru_cache(maxsize=65536)
def first(seq, target):
    picks = [t for t, a in enumerate(seq, 1) if a in "AB"]
    if not picks:
        return "0.-.0.0", 0, 0, 0
    f = picks[0]
    a = seq[f-1]
    bad = next((t for t in picks if seq[t-1] != target), 0)
    changed = next((t for t in range(f+1, 25) if seq[t-1] != a), 0)
    return f"{f}.{a}.{bad}.{changed}", 1, int(bool(bad)), int(bool(changed))


def begin(seq, t):
    i = t-1
    while i and seq[i-1] == seq[t-1]:
        i -= 1
    return i+1


def add(c, seq, target, errors, t, asked, f, u, clocks, activity):
    c["runs"] += 1
    c["queries"] += len(asked)
    c["ever_pick"] += activity[1]
    c["ever_wrong"] += activity[2]
    c["retracted"] += activity[3]
    if not t:
        c["clean"] += 1
    else:
        c["dirty"] += 1
        c["target"] += int(target in "AB")
        c["unsplit"] += int(not f)
        c["split_late"] += int(f >= t)
        tag = seq[t-1]
        if tag in "AB":
            c["matched2"] += int(target in "AB")
            if tag == target:
                c["hit"] += 1
                start = begin(seq, t)
                c["zero"] += int(start == t)
                c["lead"] += t-start
                c["by_U"] += int(start <= u)
                free = clocks[4*(start-1):4*(start-1)+2]
                c["both_free"] += int(all(d not in "124" for d in free))
            else:
                c["wrong"] += 1
        else:
            c[{"D": "double", "N": "neither", "?": "mixed", "C": "conflict"}[tag]] += 1

    for i in asked:
        picked = seq[i-1] in "AB"
        if picked:
            c["held"] += 1
        if i in errors:
            c["original_errors"] += 1
            c["saved" if picked and seq[i-1] == target else "missed"] += 1
        else:
            c["cost" if picked else "kept"] += 1
            if picked and not t:
                c["clean_cost"] += 1


def cause(world, row, methods, target, t, complete):
    """Diagnostic waterfall for true single-line errors, mutually exclusive."""
    assert target in "AB" and t
    k = t-1
    f = int(world["F"])
    if methods["local"][k] == target:
        return "hit"
    if f == 0:
        return "no_divergence"
    if f >= t:
        return "not_yet"
    if row["profile"] == "noY":
        return "no_external"
    if int(world["U"]) >= t:
        return "no_marker"
    if methods["known"][k] == target:
        return "clock"
    if methods["backfill"][k] == target:
        return "late"
    if complete[k] == target:
        return "omitted"
    return "unresolved"


def read(data):
    return list(DictReader(StringIO(data)))


def outputs(stage, files):
    scores = defaultdict(Counter)
    details = defaultdict(Counter)
    reasons = defaultdict(Counter)
    examples = defaultdict(dict)
    context = {}
    for machine in ("queue", "cool"):
        name = stage+"_"+machine
        worlds = read(files[name+"_work.csv"])
        marks = read(files[name+"_marks.csv"])
        full = {r["world"]: decode(r["known"]) for r in marks
                if r["profile"] == "now" and r["offset"] == "0"}
        summaries = []
        for row in marks:
            world = worlds[int(row["world"])]
            gate, profile, clocks = world["gate"], row["profile"], row["clocks"]
            methods = decisions(row)
            target, errors, starts = view(world)
            u, f = starts[0], int(world["F"])
            onset = {k: first(seq, target) for k, seq in methods.items()}
            summaries.append((row["slot"], target, *starts, *(onset[k][0] for k in METHODS)))
            for v, t in enumerate(starts):
                panel = "dense" if not v else "sparse"
                asked = range(1, 25) if not v else range(v-1 or 4, 25, 4)
                for k, seq in methods.items():
                    add(scores[machine, panel, gate, k], seq, target, errors, t,
                        asked, f, u, clocks, onset[k])
                add(details[machine, panel, gate, profile, row["offset"]], methods["local"],
                    target, errors, t, asked, f, u, clocks, onset["local"])
                if not t:
                    continue

                def remember(label):
                    if label not in examples[machine]:
                        examples[machine][label] = {
                            "slot": int(row["slot"]), "world": int(row["world"]), "gate": gate,
                            "offset": int(row["offset"]), "profile": profile, "effect": target,
                            "view": "dense" if not v else v-1, "F": f, "U": u, "T": t,
                            "states": {m: word[t-1] for m, word in methods.items()},
                            "local_candidates": row["local"][t-1],
                            "local_start": (begin(methods["local"], t)
                                            if methods["local"][t-1] in "AB" else 0)}

                k = t-1
                act = methods["local"][k]
                if target in "AB":
                    why = cause(world, row, methods, target, t, full[row["world"]])
                    reasons[machine, panel][why] += 1
                    if not v and methods["four"][k] == target:
                        remember("earlier_without_common_input")
                    if why == "hit":
                        a = begin(methods["local"], t)
                        if all(d not in "124" for d in clocks[4*(a-1):4*(a-1)+2]):
                            remember("uncalibrated")
                        if t > a:
                            remember("sparse_advance")
                    if why == "late":
                        remember("backfill_only")
                    if why == "clock":
                        remember("clock_ambiguity")
                    if methods["literal"][k] in "AB" and methods["literal"][k] != target:
                        remember("false_alignment")
                if gate.startswith("twin") and act in "AB":
                    remember("misleading_twin")
        context[name+"_onsets.csv"] = tab("slot target dense p0 p1 p2 p3 "+" ".join(METHODS),
                                            summaries)

    def summarized(data, fields, columns):
        return tab(fields+" "+" ".join(columns),
                   ((*key, *(values[k] for k in columns)) for key, values in sorted(data.items())))

    context[stage+"_scores.csv"] = summarized(scores, "machine view gate method", COLUMNS)
    context[stage+"_clocks.csv"] = summarized(details, "machine view gate profile offset", COLUMNS)
    context[stage+"_reasons.csv"] = summarized(reasons, "machine view", REASONS)
    context[stage+"_examples.json"] = pretty(examples)
    return context
