"""Sensitivity controls. Errors are injected, not measured model performance."""

import argparse
import json
from collections import Counter
from random import Random

from agent_core import dump
from research.experiments import (
    REPAIR,
    SIZE,
    bounds,
    catalog,
    matches,
    meter_for,
    repair,
    score,
    search,
)


def panel(meter, seed=718, n=1000, common=0.0):
    """Same first vote and error probability. Vary only the shared fault path.

    For a controlled fraction of cases every voter inherits the same mistake
    or success. Otherwise each receives a separate draw. A vote costs the
    same on both paths. A majority is an experimental prediction, not proof.
    """
    rng = Random(seed)
    stats = Counter()
    for i in range(n):
        target = rng.randrange(2)
        shared = rng.random() < common
        errors = [rng.random() < 0.20 for _ in range(5)]
        votes = [target ^ int(errors[0] if shared else e) for e in errors]
        prompt = dump({"item": i, "question": "Does this item satisfy the rule?"})
        for j in (1, 3, 5):
            majority = int(sum(votes[:j]) > j // 2)
            stats[f"wrong_{j}"] += int(majority != target)
            stats[f"units_{j}"] += sum(
                meter(prompt) + meter(dump(v)) for v in votes[:j]
            )
            stats[f"corrected_{j}"] += int(majority == target and votes[0] != target)
            stats[f"regressed_{j}"] += int(majority != target and votes[0] == target)
    return stats


def frontier(meter):
    """Evaluate the same finite population at every stopping horizon."""
    results = {}
    for policy in REPAIR:
        results[policy] = []
        for cap in range(1, 9):
            stats = Counter()
            for t in range(1, SIZE + 1):
                stats.update(repair(t, policy, cap=cap).metrics(meter))
            results[policy].append(
                (stats["verified"], stats["input"] + stats["output"])
            )
    return results


def scale(meter, n=100):
    results = {}
    for size in (8, 32, 128, 512):
        cases = [catalog(i, total=size) for i in range(n)]
        for mode in ("top", "pages", "full", "local"):
            stats = Counter()
            for c in cases:
                if mode == "local":
                    # For a finite dictionary, bypass the message boundary entirely.
                    assert bool(matches(c.query, c.rows)) == c.duplicate
                    stats["local_rows"] += len(c.rows)
                    continue
                trial = search(c, mode, cap=size // 8)
                stats.update(score(c, trial))
                stats.update(trial.metrics(meter))
                stats["peak"] = max(
                    stats["peak"], *(meter(dump(x.context)) for x in trial.exchanges)
                )
            results[f"{size}/{mode}"] = [
                stats["missed"],
                stats["pending"],
                stats["input"] + stats["output"],
                stats["peak"],
                stats["local_rows"],
            ]
    return results


def omit_one(meter):
    """Withhold exactly one counterexample, paying for the call either way."""
    totals = Counter()
    for t in range(1, SIZE + 1):
        base = repair(t, "bounds")
        original = base.metrics(meter)
        for j in range(len(base.exchanges) - 1):
            alt = repair(t, "bounds", hide=j)
            stats = alt.metrics(meter)
            totals["interventions"] += 1
            if alt.result != "verified":
                totals["deadline_lost"] += 1
            elif stats["calls"] > original["calls"]:
                totals["later"] += 1
                totals["extra_units"] += (
                    stats["input"]
                    + stats["output"]
                    - original["input"]
                    - original["output"]
                )
            else:
                totals["other"] += 1
    return totals


def revoke():
    """At each prefix revoke one fact. Can a cache of just tight bounds recover?"""
    attempts = changed = lost = 0
    for t in range(1, SIZE + 1):
        tests = []
        for step in repair(t, "bounds").exchanges[:-1]:
            tests.append(step.observation["counterexample"])
            low, high = bounds(tests)
            live = [test for test in tests if test in ((low - 1, False), (high, True))]
            for fact in tests:
                attempts += 1
                rebuilt = bounds([x for x in tests if x != fact])
                reduced = bounds([x for x in live if x != fact])
                changed += int(rebuilt != (low, high))
                lost += int(rebuilt != reduced)
    return {
        "revocations": attempts,
        "would_serve_stale_bounds": changed,
        "forgot_backup": lost,
    }


def repeats():
    rows = []
    for seed in (7, 42, 718, 2026, 31415):
        cases = [catalog(i, seed) for i in range(1000)]
        top = sum(score(c, search(c, "top"))["missed"] for c in cases)
        exact = sum(score(c, search(c, "pages"))["missed"] for c in cases)
        votes = panel(len, seed)
        rows.append(
            {
                "seed": seed,
                "top": top,
                "pages": exact,
                "initial": votes["wrong_1"],
                "final": votes["wrong_5"],
                "regressed": votes["regressed_5"],
            }
        )
    return rows


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--meter", choices=["o200k_base", "chars"], default="chars")
    args = parser.parse_args()
    meter = meter_for(args.meter)
    print(
        json.dumps(
            {
                "meter": args.meter,
                "omit_one": omit_one(meter),
                "revoke": revoke(),
                "seeds": repeats(),
                "frontier": frontier(meter),
                "scaling": scale(meter),
                "panel": {f"{p}": panel(meter, common=p) for p in (0, 0.5, 1)},
            },
            indent=2,
        )
    )
