"""Read a compact trace as individual work and local decisions.

Example: python3.14 -B inspect_run.py dev latch 2 local
"""

import csv
import json
from pathlib import Path

import field
from policy import decide
from twostream import as_seen


def read(name):
    with Path(name+".csv").open(encoding="ascii", newline="") as f:
        return list(csv.DictReader(f))


def describe(machine, job, row, method):
    if method not in field.METHODS or not row[method]:
        raise ValueError("no such schedule in this case")
    events = field.dates(job)
    grid = field.timeline(machine, events, row[method])
    baseline = field.timeline(machine, events, row["direct"])
    hist = {"A": [], "B": []}
    for item, before in zip(grid, baseline, strict=True):
        name = item["id"][0]
        i = int(item["id"][1:])
        r = item["arrived"]
        past = hist[name]
        if method == "patch"+name and i == int(row["turn"]):
            a = past[-1][0]
            past[-1] = [a, a+2]
        if method in ("local", "stale", "erased", "patchA", "patchB"):
            known = [] if method == "erased" else past[:-1] if method == "stale" else past[:]
            assert item["action"] == decide(r, known) and all(d <= r for a, d in known)
            item["memory"] = known
        hist[name].append([r, item["times"][2]])
        item["change"] = item["total"]-before["total"]
    return grid


def censor(machine, job, row):
    """Post hoc audit cut with one missing receipt and no missing physical jobs."""
    events = field.dates(job)
    arm = {k: field.timeline(machine, events, row[m])
           for k, m in (("base", "direct"), ("trial", "local"))}
    end = max(r["times"][2] for batch in arm.values() for r in batch)
    rows = []
    for label, batch in arm.items():
        for item in batch:
            last = label == "trial" and item["id"] == "B7"
            rows.append(dict(arm=label, id=item["id"], times=item["times"],
                             seen=end+3 if last else item["times"][2]))
    rows.sort(key=lambda e: e["seen"])
    cuts = []
    for t in (end+1, end+3, end+4):
        got = as_seen(rows, t)
        complete = all(len(d) == 16 for d in got.values())
        assert complete == (t == end+4)
        cuts.append(dict(before=t, complete=complete,
                         joint=bool(int(row["joint"])) if complete else None,
                         missing_trial=sorted(set(got["base"])-set(got["trial"]))))
    return {"receipts": rows, "cuts": cuts}


def outputs(stage):
    examples = {}
    jobs = field.inputs(stage)
    for machine in field.RIGS:
        found = set()
        for row in read(stage+"_"+machine):
            key = "improved_no_slower" if int(row["clean"]) else (
                "improved_but_slower" if int(row["joint"]) else
                "acted_no_joint" if int(row["who"]) else "no_act")
            if key in found:
                continue
            found.add(key)
            number = int(row["case"])
            job = jobs[number]
            item = {m: describe(machine, job, row, m)
                    for m in ("direct", "local", "patchA", "patchB") if row[m]}
            item.update(case=number, inputs=job)
            if machine == "latch":
                item["audit_cut"] = censor(machine, job, row)
            examples.setdefault(machine, {})[key] = item
    return {stage+"_examples.json": json.dumps(examples, sort_keys=True, indent=2)+"\n"}


if __name__ == "__main__":
    import sys
    stage, machine, key, method = sys.argv[1:]
    if machine not in field.RIGS or stage not in ("dev", "test") or not key.isdecimal():
        raise ValueError("use stage, rig, numeric case and method")
    row = read(stage+"_"+machine)[int(key)]
    print(json.dumps(describe(machine, field.inputs(stage)[int(key)], row, method), indent=2))
