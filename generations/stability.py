"""Reorder the same pool, keep every hidden scenario and the original sampler fixed."""

import json
from collections import Counter
from random import Random

from agent_core import sha

from . import forecast, orders
from .lineage import serialized
from .record import load
from .replay import document

PERMUTATIONS = range(50000, 50032)
LEVELS = (16, 128)


def permute(inputs, seed):
    files = forecast.ARCHIVE
    previous = {k: json.loads(inputs[k]) for k in files}
    pool = [order for name in files for order in previous[name]["orders"].values()]
    Random(seed).shuffle(pool)
    fresh = {forecast.MINE: inputs[forecast.MINE]}
    choices = iter(pool)
    for name, record in previous.items():
        record["orders"] = {key: next(choices) for key in record["orders"]}
        fresh[name] = serialized(record)
    return fresh


def report():
    inputs = forecast.materials()
    doc = document(load("missing11"))
    picks = {n: [] for n in LEVELS}
    options = {}
    for seed in PERMUTATIONS:
        same_pool = permute(inputs, seed)
        for n in LEVELS:
            _, curve = forecast.estimate(same_pool, n)
            plan = curve[1][1]
            name = sha(plan)
            options[name] = plan
            picks[n].append(name)
            options["immediate"] = curve[0][1]
    hours = {k: orders.total(doc, v)[1]["hours"] for k, v in options.items()}
    report = {
        "n": len(PERMUTATIONS),
        "draws": sha({str(n): v for n, v in picks.items()}),
    }
    for n, row in picks.items():
        report[str(n)] = {
            "distinct_choices": len(set(row)),
            "hours_left": dict(sorted(Counter(str(hours[k]) for k in row).items())),
            "below_two": sum(hours[k] < 2 for k in row),
        }
    for label, pressure in (("new", False), ("pressure", True)):
        rows = [
            forecast.evaluate(
                forecast.hidden_orders(doc, s, pressure=pressure), options
            )
            for s in forecast.SEEDS
        ]
        totals = {k: sum(r[k] for r in rows) for k in rows[0]}
        for n, keys in picks.items():
            values = [totals[k] for k in keys]
            report[str(n)][label] = {
                "mean": round(sum(values) / (len(rows) * len(values)), 3),
                "low": round(min(values) / len(rows), 3),
                "high": round(max(values) / len(rows), 3),
                "below_immediate_mean": sum(v < totals["immediate"] for v in values),
            }
        diff = [
            totals[b] - totals[a] for a, b in zip(picks[16], picks[128], strict=True)
        ]
        report["longer_" + label] = {
            "wins": sum(d > 0 for d in diff),
            "ties": diff.count(0),
            "losses": sum(d < 0 for d in diff),
        }
    return report


if __name__ == "__main__":
    print(json.dumps(report(), indent=2, sort_keys=True))
