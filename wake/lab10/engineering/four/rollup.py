"""Totals with explicit scopes. No root-level mixing of different horizons."""

from collections import Counter, defaultdict
from pathlib import Path

from records import read, table


def aggregate():
    counts = defaultdict(Counter)
    for stage in ("dev", "hold"):
        for row in read(Path(stage + "_scores.csv").read_bytes()):
            kind, gate, mode, method = (row.pop(k) for k in ("kind", "gate", "mode", "method"))
            scopes = ["all"] + (["fixed"] if gate in ("X", "Y") else [])
            for scope in scopes:
                counts[stage, kind, mode, scope, method].update({k: int(v) for k, v in row.items()})
    data = []
    for (s, k, m, scope, p), c in sorted(counts.items()):
        c.setdefault("lead6", 0)
        c.setdefault("lead7", 0)
        data.append(dict(stage=s, kind=k, mode=m, scope=scope, method=p, **c))
    return {"totals.csv": table(data)}


def verify():
    import csv

    with open("totals.csv", encoding="ascii") as f:
        groups = list(csv.DictReader(f))
    for stage in ("dev", "hold"):
        with open(stage + "_scores.csv", encoding="ascii") as f:
            raw = list(csv.DictReader(f))
        for r in groups:
            if r["stage"] != stage:
                continue
            inputs = [x for x in raw if all(x[k] == r[k] for k in ("kind", "mode", "method"))
                      and (r["scope"] == "all" or x["gate"] in ("X", "Y"))]
            if len(inputs) != (5 if r["scope"] == "all" and r["mode"] == "n" else 2):
                raise ValueError("rollup group")
            for key in r.keys() - {"stage", "mode", "kind", "method", "scope"}:
                if int(r[key]) != sum(int(x.get(key, 0)) for x in inputs):
                    raise ValueError((key, r))
    if len(groups) != 92:
        raise ValueError("rollup count")
    print("checked", len(groups), "scope totals", flush=True)
