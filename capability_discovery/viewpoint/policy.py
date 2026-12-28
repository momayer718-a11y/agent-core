"""A table learner. Inputs are anonymous handles and labelled reference trials."""

from collections import Counter, defaultdict
from dataclasses import dataclass

from .world import Key, Readings, Views

Trial = tuple[dict[str, int], int]
Bank = dict[Key, list[Trial]]


@dataclass(frozen=True)
class Rule:
    views: Views
    decode: dict[Readings, int]

    def predict(self, readings: Readings) -> int | None:
        return self.decode.get(readings)


STOP = Rule((), {})
Plan = dict[Key, Rule]


@dataclass(frozen=True)
class Candidate:
    rule: Rule
    resolved: int
    spread: int


def fit(trials: list[Trial], views: Views) -> Candidate:
    """Prefer outcomes that imply one label. Ties follow the handle order."""
    groups = defaultdict(Counter)
    for frame, label in trials:
        groups[tuple(frame[v] for v in views)][label] += 1
    decode = {obs: next(iter(c)) for obs, c in groups.items() if len(c) == 1}
    resolved = sum(groups[obs].total() for obs in decode)
    # Number of ordered pairs with different sensor readings.
    spread = len(trials) ** 2 - sum(c.total() ** 2 for c in groups.values())
    return Candidate(Rule(views, decode), resolved, spread)


def passes(rule: Rule, checks: list[Trial]) -> bool:
    return {y for _, y in checks} == {0, 1} and all(
        rule.predict(tuple(frame[v] for v in rule.views)) == y for frame, y in checks
    )


def leaders(rows: list[Trial], handles: Views) -> list[Rule]:
    choices = [fit(rows, (v,)) for v in handles]
    high = max(o.resolved for o in choices)
    return [o.rule for o in choices if o.resolved == high and high > 0]


def request(rules: list[Rule], frames: list[dict[str, int]], *, disagreement: bool):
    """Select an index using readings alone, before the host releases a label."""
    for i, frame in enumerate(frames):
        predictions = {r.predict(tuple(frame[v] for v in r.views)) for r in rules}
        if (
            predictions
            and None not in predictions
            and (len(predictions) > 1) == disagreement
        ):
            return i
    return None


def propose(bank: Bank, handles: Views) -> dict[str, Plan]:
    pool = {key: {v: fit(rows, (v,)) for v in handles} for key, rows in bank.items()}

    def best(group):
        return max(handles, key=lambda v: sum(pool[k][v].resolved for k in group))

    fixed = best(tuple(pool))
    proposals = defaultdict(dict)
    for key, options in pool.items():
        cue, goal = key
        same_cue = [k for k in pool if k[0] == cue]
        same_goal = [k for k in pool if k[1] == goal]
        chosen = {
            "fixed": fixed,
            "cue_only": best(same_cue),
            "goal_only": best(same_goal),
            "max_spread": max(handles, key=lambda v: options[v].spread),
            "active": best([key]),
        }
        for name, action in chosen.items():
            proposals[name][key] = options[action].rule
        proposals["scan"][key] = fit(bank[key], handles).rule
    return dict(proposals)


def validate(plan: Plan, checks: Bank, *, keep_attempts=False) -> Plan:
    """Reject partial or unsupported rules. Fixed baselines still take their views."""
    accepted = {}
    for key, trials in checks.items():
        rule = plan.get(key, STOP)
        if passes(rule, trials):
            accepted[key] = rule
        else:
            accepted[key] = Rule(rule.views, {}) if keep_attempts else STOP
    return accepted


def transfer(old: Plan, audit: Bank | None, repairs: Plan, keys) -> tuple[Plan, Plan]:
    """An absent labelled audit gives no basis for applying an old rule."""
    if audit is None:
        return {}, {}
    vetted = validate(old, audit)
    guarded = {
        k: vetted[k] if vetted.get(k, STOP).decode else repairs.get(k, STOP)
        for k in keys
    }
    return vetted, guarded
