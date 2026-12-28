"""In hindsight, what is the best single commitment across an entire panel?

Every feasible commitment is scored on every row. The other seat can respond
optimally on each row. The panel winner uses the whole panel and is not an
out-of-sample policy. Compare it with the mean of row-wise maxima separately.
"""

import hashlib
import json
from functools import cache
from itertools import product

from . import forecast, orders
from .record import load
from .replay import document


def _enumerate(rows, stock, links, endpoints):
    """Enumerate all feasible choices, including omissions, within one seat."""
    # Keep stock use, raw points, chosen endpoints, and a canonical plan.
    states = [((0,) * len(stock), 0, frozenset(), ())]
    for key, row in sorted(rows.items()):
        choices = [
            (mode, option["points"], tuple(option["use"].get(k, 0) for k in stock))
            for mode, option in sorted(row["modes"].items())
        ]
        updated = states.copy()
        for used, score, chosen, plan in states:
            for mode, gain, need in choices:
                after = tuple(a + b for a, b in zip(used, need))
                if all(a <= b for a, b in zip(after, stock.values())):
                    updated.append(
                        (after, score + gain, chosen | {key}, plan + ((key, mode),))
                    )
        states = updated
    out = []
    for used, score, chosen, plan in states:
        score += sum(d for a, b, d in links if a in chosen and b in chosen)
        flags = sum(1 << j for j, key in enumerate(endpoints) if key in chosen)
        out.append((used, score, flags, plan))
    return out


def _index(plans, capacity, start, stop):
    """Map a few resource limits to sets of compatible first-seat plan indices."""
    buckets = {}
    for i, (used, *_) in enumerate(plans):
        buckets.setdefault(used[start:stop], set()).add(i)
    table = {}
    for limits in product(*(range(n + 1) for n in capacity[start:stop])):
        ids = set()
        for cost, group in buckets.items():
            if all(a <= b for a, b in zip(cost, limits)):
                ids.update(group)
        table[limits] = ids
    return table


def _solver(doc):
    """Split by seat, join by remaining inventory, then add cross-seat links."""
    stock, links = doc["stock"], doc["links"]
    own = {k: v for k, v in doc["orders"].items() if v["site"] in forecast.DESK}
    other = {k: v for k, v in doc["orders"].items() if k not in own}
    edges = [
        (a, b, d) if a in own else (b, a, d)
        for a, b, d in links
        if (a in own) != (b in own)
    ]
    plans = _enumerate(own, stock, links, [a for a, _, _ in edges])
    endpoints = [b for _, b, _ in edges]
    # This panel has four cross-seat links. Keep all scores, even for plans
    # dominated on one row, since the same plan must serve every row.
    bonus = [
        sum(d for j, (_, _, d) in enumerate(edges) if mask & (1 << j))
        for mask in range(1 << len(edges))
    ]
    adjusted = [
        [score + bonus[mask & flags] for _, score, flags, _ in plans]
        for mask in range(len(bonus))
    ]
    capacity = tuple(stock.values())
    mid = len(capacity) // 2
    left = _index(plans, capacity, 0, mid)
    right = _index(plans, capacity, mid, len(capacity))

    @cache
    def compatible(used):
        remaining = tuple(a - b for a, b in zip(capacity, used))
        return tuple(left[remaining[:mid]] & right[remaining[mid:]])

    def score_all(rows):
        if rows.keys() != other.keys():
            raise AssertionError("changed foreign order ids")
        # The other seat can always post nothing.
        values = [s for _, s, _, _ in plans]
        for used, points, mask, _ in _enumerate(rows, stock, links, endpoints):
            base = adjusted[mask]
            for i in compatible(used):
                score = base[i] + points
                values[i] = max(values[i], score)
        return values

    return plans, other, score_all


def _panel(other, seed, pressure):
    """Take just the modes at the original hidden positions. Keep all links."""
    sample = orders.build(seed, 18, {}, linked=True, version=13)["orders"]
    rows = {k: dict(v, modes=sample[k]["modes"]) for k, v in other.items()}
    if pressure:
        for row in rows.values():
            for mode in row["modes"].values():
                use = mode["use"]
                use["hours"] = max(2, use.get("hours", 0))
    return rows


def _digest(rows):
    data = json.dumps(rows, sort_keys=True, separators=(",", ":")).encode()
    return hashlib.sha256(data).hexdigest()


def report(reference=None):
    """Accept an in-memory forecast.report() or run it afresh for comparison."""
    if reference is None:
        reference = forecast.report()
    plans, other, score_all = _solver(document(load("missing11")))
    indices = {plan: i for i, (_, _, _, plan) in enumerate(plans)}
    policies = {
        name: indices[tuple(sorted(plan.items()))]
        for name, plan in reference["plans"].items()
    }

    def project(scores):
        row = {name: scores[i] for name, i in policies.items()}
        row["informed"] = max(scores)
        return row

    if project(score_all(other)) != reference["observed_orders_if_locked"]:
        raise AssertionError("observed case disagrees")
    if {k: plans[i][1] for k, i in policies.items()} != reference["partial_only"]:
        raise AssertionError("partial scores disagree")

    result = {"feasible_commitments": len(plans)}
    totals = {}
    winners = {}
    for name, pressure in (("new", False), ("pressure", True)):
        total = [0] * len(plans)
        rows = []
        for seed in forecast.SEEDS:
            values = score_all(_panel(other, seed, pressure))
            total = [a + b for a, b in zip(total, values)]
            rows.append(project(values))
        n = len(rows)
        digest = _digest(rows)
        if digest != reference[name]["scores"] or n != reference[name]["n"]:
            raise AssertionError(f"{name}: per-row forecast scores disagree")
        best = max(total)
        winner = total.index(best)
        informed = sum(row["informed"] for row in rows)
        totals[name] = total
        winners[name] = winner
        result[name] = {
            "n": n,
            "scores": digest,
            "best_fixed_mean": best / n,
            "best_fixed_plan": dict(plans[winner][3]),
            "best_fixed_ties": total.count(best),
            "matching_policies": sorted(
                k for k, i in policies.items() if total[i] == best
            ),
            "informed_mean": informed / n,
            "informed_minus_best_fixed": (informed - best) / n,
        }
    for src, dst in (("new", "pressure"), ("pressure", "new")):
        result[src]["transfer"] = {
            "to": dst,
            "mean": totals[dst][winners[src]] / result[dst]["n"],
        }
    return result


if __name__ == "__main__":
    print(json.dumps(report(), indent=2, sort_keys=True))
