"""Does planning against acceptance conditions change what is worth asking?

Enumerate latent worlds. One policy forecasts, another prices the same
evidence constraint during planning. Both face the same final safety check.
"""

import json
from collections import Counter
from dataclasses import replace

from frontiers.kernel.lab import DEFAULT, PROBES, Model, Policy, evaluate


def path(data, policy):
    history = {}
    for _ in range(4):
        step = evaluate(history, policy)
        if "answer" in step:
            return tuple(history), step["answer"]
        for name in step["need"]:
            if name in history:
                raise AssertionError("duplicate request")
            history[name] = data[name]
    raise AssertionError("no terminal result")


def evaluate_policy(policy, actual):
    totals = Counter()
    routes = Counter()
    costs = policy.costs
    for bad, bits, prob in actual.worlds():
        data = dict(zip(PROBES, bits, strict=True))
        seq, result = path(data, policy)
        choice = result["proposal"]
        # Independent acceptance check against facts, without using the engine.
        missing = object()
        seen = {k: data[k] for k in seq}
        if choice != "review":
            if seen.get("stamp") == 1:
                expected = seen["policy"] != seen["observed"]
            elif seen.get("stamp") == 0 and seen["review"] == seen["report"]:
                expected = bool(seen["review"])
            else:
                expected = missing
            if expected is missing or expected != (choice == "block"):
                raise AssertionError("unsupported verdict")
        routes[",".join(seq) or "stop"] += prob
        totals["queries"] += prob * len(seq)
        totals["review"] += prob * (choice == "review")
        totals["guard_changed"] += prob * (result["statistical"] != choice)
        totals["miss"] += prob * (choice == "clear" and bad == 1)
        totals["false_block"] += prob * (choice == "block" and bad == 0)
    totals["loss"] = (
        totals["queries"] * costs.probe
        + totals["review"] * costs.review
        + totals["miss"] * costs.miss
        + totals["false_block"] * costs.false_block
    )
    return {
        **{k: round(v, 9) for k, v in totals.items()},
        "routes": {k: round(v, 9) for k, v in sorted(routes.items())},
    }


def study():
    weak = Model(pair_quality=0.57)
    cases = {
        "calibrated": (DEFAULT, Model()),
        "known_weak": (Policy(model=weak), weak),
        "unmodeled_drift": (DEFAULT, weak),
        "hedge_weak": (Policy(alternatives=(weak,)), weak),
        "hedge_good": (Policy(alternatives=(weak,)), Model()),
    }
    results = {}
    for name, (policy, actual) in cases.items():
        a = evaluate_policy(policy, actual)
        b = evaluate_policy(replace(policy, gated=True), actual)
        if b["guard_changed"] or any(r["queries"] > 3 for r in (a, b)):
            raise AssertionError("contract violation")
        results[name] = {"late_gate": a, "planned_gate": b}
    return results


if __name__ == "__main__":
    print(json.dumps(study(), indent=2))
