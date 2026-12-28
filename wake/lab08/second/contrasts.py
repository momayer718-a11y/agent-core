"""Within-map comparisons. The first member of each pair is the positive level."""
from itertools import product
from statistics import mean
from mechanics import require


def measures(r, run):
    return dict(first=int(r["path"][0] == "T"), coverage=int(not run["unseen"]),
                target_trips=r["path"].count("T"), total=run["total"],
                delta=run["delta"], flip=int(run["advantages"][-1] > 0),
                next_cost=run["follow"]["W"]["total"], combined=run["combined"])


def comparisons(rows, runs):
    pairs = []
    for seed in (208, 213):
        entries = {(int(r["arm"] == "F"), r["cheap"], r["top"]): (r, run)
                   for r, run in zip(rows, runs, strict=True) if r["seed"] == seed}
        require(len(entries) == 8, "incomplete map")
        for i, factor in enumerate(("arm", "cheap", "top")):
            for bits in product((0, 1), repeat=2):
                members = [entries[bits[:i] + (level,) + bits[i:]] for level in (1, 0)]
                a, b = [measures(*member) for member in members]
                positive, negative = [m[0] for m in members]
                pairs.append(dict(seed=seed, factor=factor, plus=positive["slot"], minus=negative["slot"],
                                  diff={k: a[k] - b[k] for k in a}))
    return pairs


def average(pairs):
    return {k: mean(p["diff"][k] for p in pairs) for k in pairs[0]["diff"]}


def effects(pairs, rows, seed=None):
    selected = [p for p in pairs if seed is None or p["seed"] == seed]
    out = {}
    for factor in ("arm", "cheap", "top"):
        subset = [p for p in selected if p["factor"] == factor]
        values = [p["diff"]["first"] for p in subset]
        out[factor] = dict(pairs=len(subset), positive=values.count(1), negative=values.count(-1),
                           same=values.count(0), mean=average(subset))
        if factor == "arm":
            for cheap in (0, 1):
                part = [p for p in subset if rows[p["plus"]-1]["cheap"] == cheap]
                out["arm_cheap" if cheap else "arm_expensive"] = dict(pairs=len(part), mean=average(part))
    return out
