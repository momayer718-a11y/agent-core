"""Produce matched controls, paired tails and exact decision-view classes."""

import csv
import json
from collections import Counter, defaultdict
from io import StringIO
from pathlib import Path

from crossings import Case, STOP, arrivals
from cycles import Cycle, orbit, pair_codes, properties
from initial import save
from intervene import EXTRA, change_summary, interventions, signals
from measure import Audit, changes, encode, flags_line, total
from viewgroups import groups


def ledger(source):
    for name in sorted(source):
        if not name.startswith("cases_"):
            continue
        for row in csv.DictReader(StringIO(source[name].decode("ascii"))):
            case = Case(*[row[x] for x in "bcde"], int(row["h"]))
            yield case, row, bytes.fromhex(row["K"]), bytes.fromhex(row["L"])


def classes(views, records):
    summary = {}
    per_class = []
    for label, entries in views.items():
        verdict = groups(entries)
        summary[label] = dict(**verdict, decisions=len(entries), ties=len(records)-len(entries))
        cells = {}
        for row in entries:
            frozen = tuple(tuple(line) for line in row["signal"])
            yes, no = cells.setdefault(frozen, ([], []))
            (yes if row["action"] == 0 else no).append(row["id"])
        for group, (yes, no) in enumerate(cells.values()):
            per_class.append([label, group, len(yes), len(no), min(len(yes), len(no)),
                              yes[0] if yes else "", no[0] if no else ""])
    return {"views.json": (json.dumps(summary, indent=2, sort_keys=True)+"\n").encode(),
            "classes.csv": encode([["scope", "ordinal", "release", "keep", "minimum",
                                    "first_release", "first_keep"], *per_class]),
            "labels.csv": encode([["key", "net", "preferred_wait"], *records])}


def stage_two(source):
    rows = defaultdict(list)
    measures = defaultdict(Counter)
    persistence = defaultdict(Counter)
    views = {"decision": [], "complete": []}
    records = []
    checks = Audit()
    tags = ("flat_L", "return_L", "flat_P", "return_P")
    header = ["b", "c", "d", "e", "h", *EXTRA, "net_F", "net_P",
              *[key+"_"+field for key in tags for field in Cycle._fields]]
    for case, old, k, l in ledger(source):
        orders = [arrivals(case, n) for n in range(STOP)]
        runs = interventions(orders, k, l)
        lk = changes(k, l)
        fk = changes(k, runs["F"])
        pk = changes(k, runs["P"])
        findings = change_summary(lk, fk, pk)
        scopes = ["all"] + [f for f in ("act", "miss", "valid") if old[f] == "1"]
        for scope in scopes:
            measures[scope].update(findings)
        for label, change in (("F-K", fk), ("P-K", pk), ("L-F", changes(runs["F"], l))):
            checks.record(label, change, scopes)
        extra = []
        for label, other in (("L", l), ("P", runs["P"])):
            pair = pair_codes(k, other)
            for recurring in (False, True):
                tag = ("return_" if recurring else "flat_")+label
                cycle = orbit(case, recurring, pair)
                extra.extend(cycle)
                findings = properties(cycle)
                for scope in scopes:
                    persistence[tag, scope].update(findings)
        rows[case.b].append([*case, *(runs[m].hex() for m in EXTRA),
                             total(fk), total(pk), *extra])
        if old["valid"] == "1":
            name = "_".join(map(str, case))
            cost = total(lk)
            records.append([name, cost, int(cost > 0) if cost else ""])
            if cost:
                a, ab = signals(orders, k, l, case.h)
                for label, signal in (("decision", a), ("complete", ab)):
                    views[label].append(dict(id=name, signal=signal, action=int(cost > 0)))

    out = classes(views, records)
    out["matched.csv"] = flags_line(measures)
    out["effects.csv"] = checks.export()
    fields = list(persistence["flat_L", "all"].keys())
    data = [["test", "scope", *fields]]
    for key, summary in sorted(persistence.items()):
        data.append([*key, *(summary[f] for f in fields)])
    out["tails.csv"] = encode(data)
    for b, entries in rows.items():
        out["extra_"+b+".csv"] = encode([header, *entries])
    return out


if __name__ == "__main__":
    raw = {p.name[4:]: p.read_bytes() for p in Path(".").glob("dev_cases_*.csv")}
    save(stage_two(raw), "dev")
