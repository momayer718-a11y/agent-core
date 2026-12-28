"""Descriptive statistics, retaining source and derived denominators."""
from collections import Counter
from statistics import mean
from contrasts import comparisons, effects
from mechanics import advantage


def group(rows, runs, arm):
    chosen = [(r, run) for r, run in zip(rows, runs, strict=True) if r["arm"] == arm]
    return dict(n=len(chosen), paths=dict(Counter(r["path"] for r, _ in chosen)),
                first=sum(r["path"].startswith("T") for r, _ in chosen),
                both=sum(not x["unseen"] for _, x in chosen),
                flips=sum(x["advantages"][-1] > 0 for _, x in chosen),
                initial_mean=mean(x["advantages"][0] for _, x in chosen),
                end_mean=mean(x["advantages"][-1] for _, x in chosen),
                mean_loss=mean(x["loss"] for _, x in chosen),
                mean_total=mean(x["total"] for _, x in chosen),
                mean_combined=mean(x["combined"] for _, x in chosen))


def channel(runs, key):
    items = [x["follow"][key] for x in runs]
    return dict(n=len(items), paths=dict(Counter(x["path"] for x in items)),
                mean_cost=mean(x["total"] for x in items),
                changed=sum(x["states"][0] != x["states"][-1] for x in items),
                flips_at_start=sum(advantage(x["states"][0]) > 0 for x in items),
                mean_loss=mean(x["loss"] for x in items))


def aggregate(rows, runs):
    pairs = comparisons(rows, runs)
    stats = dict(arms={a: group(rows, runs, a) for a in "FN"},
                 by_map={str(s): effects(pairs, rows, s) for s in (208, 213)},
                 pooled=effects(pairs, rows),
                 channels={k: channel(runs, k) for k in "WBRD"})
    return pairs, stats
