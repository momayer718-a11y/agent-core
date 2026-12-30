"""Score warnings and pair equal prefixes with different hidden capacities."""

from collections import Counter, defaultdict
from fractions import Fraction

from pairs import load_run
from run_grid import checked, table
from sweep import START, decode


STRATEGIES = ("gate", "agree", "viable")
METRICS = ("at_T added_unnamed first lead catch waste miss keep right wrong "
           "abstain fixed_right pruned empty").split()
COLUMNS = ("n at_T added_unnamed lead catch waste miss keep right wrong abstain "
           "fixed_right pruned empty random_T random_catch").split()


def risk(c, path, work, j):
    target = int(c["cutoff"]) - START + 1
    t_exists = bool(c["T"])
    holds = [mark[j] == "1" for _, _, mark in path]
    first = next((k + START - 1 for k, x in enumerate(holds) if x), "")
    at_t = int(t_exists and holds[target])
    lead = 0
    if at_t:
        while lead <= target and holds[target - lead]:
            lead += 1
    caught = wasted = 0
    for s, h in zip(work, holds):
        if s[0] == "1" and h:
            if s[1] == "1":
                wasted += 1
            else:
                caught += 1
    note, invalid, badges = path[target]
    fired_blind = int(at_t and note.calls[0] == "-")
    # The agreement strategy keeps the primary name if there is one.
    k = badges[-1] if j == 2 else note.calls[0].lower()
    correct = int(k != "-" and k == c["effect"])
    wrong = int(k != "-" and k != c["effect"])
    none = int(k == "-")
    fixed = int(k != "-" and c["effect"] == "a")
    mask = note.a | note.b
    reduced = int(j == 2 and bool(mask & invalid))
    empty = int(not (mask & ~invalid if j == 2 else mask))
    return (at_t, fired_blind, first, lead, caught, wasted, int(c["denied"]) - caught,
            int(c["served"]) - wasted, correct, wrong, none, fixed, reduced, empty)


def twins(cases, flows, logs):
    names = "world distance gap wait rush drive neighbor lead report".split()
    index = defaultdict(dict)
    for c in cases:
        index[tuple(c[k] for k in names)][c["link"]] = c
    rows = []
    for entry in index.values():
        base, bypass, rival = (entry[k] for k in ("direct", "bypass", "reserve"))
        checked(base["flow"] == bypass["flow"] and base["tape"] == bypass["tape"],
                "unchanged hidden capacity should be observationally equivalent")
        checked(base["effect"] == base["lead"] and bypass["effect"] == rival["effect"] == "-",
                "stop test")
        k = int(base["cutoff"]) - START + 1
        left, right = (flows[int(c["flow"])] for c in (base, rival))
        prior, other = (logs[int(c["tape"])] for c in (base, rival))
        checked(left[:k] == right[:k] and prior[:k + 1] == other[:k + 1],
                "histories differ before the direct challenge")
        extra = ""
        if base["T"]:
            checked(left[k][:2] == "10" and right[k][:2] == "11", "no conflict at T")
            extra = right[k][1]
        rows.append((base["id"], bypass["id"], rival["id"], base["cutoff"],
                     base["T"], extra, prior[k].split("|")[-1][:3]))
    return table(["direct", "bypass", "reserve", "same_until", "T_direct",
                  "reserve_output_at_T", "shared_warning"], rows)


def accounts(outputs):
    cases, _, flows, logs = load_run(outputs, "sweep")
    pairs = twins(cases, flows, logs)
    ledger, groups = [], defaultdict(Counter)
    tapes = [[decode(code) for code in seq] for seq in logs]
    for c in cases:
        part = "error" if c["T"] else "quiet"
        n = int(c["denied"]) + int(c["served"])
        for j, method in enumerate(STRATEGIES):
            row = risk(c, tapes[int(c["tape"])], flows[int(c["flow"])], j)
            ledger.append((c["id"], method, *row))
            data = dict(zip(METRICS, row))
            data.pop("first")
            k = data["catch"] + data["waste"]
            data.update(n=1, random_T=Fraction(k * int(bool(c["T"])), n),
                        random_catch=Fraction(k * int(c["denied"]), n))
            for factor in ("all", "drive", "neighbor", "wait", "report", "distance", "lead"):
                level = "*" if factor == "all" else c[factor]
                key = c["world"], c["link"], part, method, factor, level
                groups[key].update(data)
    fields = ["world", "link", "part", "method", "factor", "level"]
    group_rows = ((*key, *(counts[field] for field in COLUMNS))
                  for key, counts in sorted(groups.items()))
    return {"capacity_pairs.csv": pairs,
            "risk.csv": table(["id", "method", *METRICS], ledger),
            "risk_summary.csv": table(fields + COLUMNS, group_rows)}
