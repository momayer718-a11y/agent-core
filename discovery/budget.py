"""Equal-budget counterfactuals: a pending decision is neither a pass nor a fail."""

import random
from collections import Counter

from discovery.handoff import DOMAINS
from discovery.revalidate import CHECKS, evaluate, fixture, plan


def jobs(n=1000, seed=718):
    rows = [(d, *fixture(d, i)) for d in DOMAINS for i in range(n)]
    random.Random(seed).shuffle(rows)
    return rows


def run(rows, budget, policy):
    """No gold label available during prioritization. Partial audits are deferred."""
    if policy not in ("full", "per_case", "pooled", "smallest", "protected", "closed"):
        raise ValueError(policy)
    records = []
    for d, old, new, event in rows:
        strategy = {"full": "recheck", "closed": "reads"}.get(policy, "guarded")
        needed = plan(d, old, new, strategy)
        records.append((len(needed), d, old, new, event, needed))
    if policy == "smallest":
        records.sort(key=lambda record: record[0])
    if policy == "protected":
        # Reserve one in four check units for cases that need all four checks.
        large = [r for r in records if r[0] == len(CHECKS)]
        reserve = min(len(large), budget // (4 * len(CHECKS)))
        records = (
            large[:reserve]
            + sorted([r for r in records if r[0] < len(CHECKS)], key=lambda r: r[0])
            + large[reserve:]
        )
    remaining = budget
    results = Counter()
    for n, d, old, new, event, needed in records:
        allocation = budget // len(rows) if policy == "per_case" else remaining
        spent = min(n, allocation)
        remaining -= spent
        # Checks on unchanged inputs are inherited from the passing initial record.
        audit = [evaluate(d, check, new.__getitem__) for check in needed[:spent]]
        decision = "wait" if spent < n else "pass" if all(audit) else "reject"
        gold = all(evaluate(d, k, new.__getitem__) for k in CHECKS)
        results[decision] += 1
        results["unsafe"] += int(decision == "pass" and not gold)
        results["bad_waiting"] += int(not gold and decision == "wait")
        results["compound_waiting"] += int(event == "compound" and decision == "wait")
    results["spent"] = budget - remaining
    return dict(results)


def study():
    rows = jobs()
    return {
        str(b): {
            p: run(rows, b, p)
            for p in ("full", "per_case", "pooled", "smallest", "protected", "closed")
        }
        for b in (3000, 4500, 6000, 12000)
    }


if __name__ == "__main__":
    import json

    print(json.dumps(study(), indent=2))
