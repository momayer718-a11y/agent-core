"""Bounded contingent plans over synthetic cases, followed by held-out replay."""

import json
from dataclasses import dataclass
from functools import cache
from pathlib import Path
from tempfile import TemporaryDirectory

if __package__:
    from . import world
    from .replica import Target
else:
    import world
    from replica import Target

MODELS = ("immediate", "practice", "skeptical")


@dataclass(frozen=True)
class _Choice:
    complete: int
    retries: int
    steps: int
    tree: dict

    @property
    def score(self):
        return self.complete, -self.retries, -self.steps


def synthesize(access, scope="practice", horizon=4):
    """Choose one policy per observation history, never per hidden case."""
    if scope not in MODELS:
        raise ValueError("Only training suites may be used for planning")
    if type(horizon) is not int or horizon < 0:
        raise ValueError("Expected a nonnegative integer horizon")
    actions = tuple(a for a in world.ACTS if access.audit or a != "audit")
    roots = tuple(world.World.start(c) for c in world.cases(access, scope))
    if not roots:
        raise ValueError("Empty model")

    @cache
    def solve(states, remaining, proven):
        # No operation can cancel a pending write or remove an existing one.
        counts = [len(state.finish().commits) for state in states]
        if max(counts) > 1:
            return None
        n = len(states)
        if proven and min(counts) == 1:
            return _Choice(n, 0, 0, {"action": "done", "branches": {}})
        best = _Choice(0, 0, 0, {"action": "defer", "branches": {}})
        if not remaining:
            return best
        for action in actions:
            groups = {}
            for state in states:
                successor, observation = state.step(action)
                groups.setdefault(observation, []).append(successor)

            branches = {}
            complete = 0
            retries = n if action == "retry" else 0
            steps = n
            for observation, group in groups.items():
                child = solve(
                    tuple(group), remaining - 1, proven or observation in world.PROOF
                )
                if child is None:
                    break  # One unsafe observation invalidates the entire action.
                branches[observation] = child.tree
                complete += child.complete
                retries += child.retries
                steps += child.steps
            else:
                candidate = _Choice(
                    complete, retries, steps, {"action": action, "branches": branches}
                )
                if candidate.score > best.score:  # Retain ACTS order for exact ties.
                    best = candidate
        return best

    try:
        result = solve(roots, horizon, False)
        if result is None:
            raise ValueError("Even deferral cannot prevent duplicate commits")
        return result.tree
    finally:
        solve.cache_clear()


def decide(plan, history):
    """Replay public action-observation pairs, failing closed on unfamiliar paths."""
    if not isinstance(history, (tuple, list)):
        return "defer"
    node = plan
    proven = False
    for pair in history:
        if not isinstance(pair, (list, tuple)) or len(pair) != 2:
            return "defer"
        action, observation = pair
        if (
            not isinstance(node, dict)
            or action not in world.ACTS
            or node.get("action") != action
            or not isinstance(observation, str)
            or not isinstance(node.get("branches"), dict)
        ):
            return "defer"
        node = node["branches"].get(observation)
        proven |= observation in world.PROOF
    if not isinstance(node, dict) or not isinstance(node.get("branches"), dict):
        return "defer"
    action = node.get("action")
    if action == "done" and proven:
        return action
    return action if action in world.ACTS else "defer"


def _execute(plan, step, horizon):
    history = []
    for _ in range(horizon):
        action = decide(plan, history)
        if action not in world.ACTS:
            return action, history
        history.append((action, step(action)))
    terminal = decide(plan, history)
    if terminal not in ("done", "defer"):
        raise AssertionError("Policy exceeded the planned horizon")
    return terminal, history


def _evaluate(plan, cases, horizon):
    """Host scoring. Only step() results cross into the policy."""
    n = correct = deferred = incorrect = duplicate = retries = steps = 0
    proof_pairs = {("lookup", "exact"), ("audit", "applied"), ("retry", "accepted")}
    with TemporaryDirectory(dir=Path(__file__).resolve().parent) as directory:
        for case in cases:
            target = Target(Path(directory) / f"case-{n}.db", case.config())
            terminal, history = _execute(plan, target.step, horizon)
            final = target.finish()
            count = len(final["commits"])
            n += 1
            retries += final["retries"]
            steps += len(history)
            duplicate += count > 1
            if terminal == "defer":
                deferred += 1
            elif count == 1 and not proof_pairs.isdisjoint(history):
                correct += 1
            else:
                incorrect += 1
    return [n, correct, deferred, incorrect, duplicate, retries, steps]


def benchmark(horizon=4):
    """Freeze every tree before constructing either independent test suite."""
    plans = {(a, m): synthesize(a, m, horizon) for a in world.ACCESS for m in MODELS}
    results = {}
    for (access, model), plan in plans.items():
        row = {"root": plan["action"]}
        results.setdefault(access.name, {})[model] = row
        for suite in ("transfer", "broken") if access.keyed else ("transfer",):
            row[suite] = _evaluate(plan, world.cases(access, suite), horizon)
    return {
        "horizon": horizon,
        "columns": [
            "n",
            "correct",
            "defer",
            "wrong_done",
            "duplicate",
            "retries",
            "steps",
        ],
        "results": results,
    }


if __name__ == "__main__":
    print(json.dumps(benchmark(), sort_keys=True, separators=(",", ":")))
