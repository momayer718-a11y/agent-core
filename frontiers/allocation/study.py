"""Finite decision experiment. All labels and reliabilities are synthetic.

A planner sees a probability model and recorded observations. Only the evaluator
sees the actual hidden answer. No policy has external execution authority.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from itertools import combinations, product
from math import fsum, isfinite

PROBES = ("report", "rewrite", "review", "policy", "observed", "stamp")
State = tuple[int, ...]
EPS = 1e-12


@dataclass(frozen=True)
class Model:
    """A six-probe controlled world with correlated and complementary reads."""

    bad: float = 0.26
    reliability: float = 0.79
    independent: float = 0.75
    shared: float = 0.9
    same_scope: float = 0.65
    pair_quality: float = 0.98

    def __post_init__(self):
        # Interior probabilities give every possible history positive support
        # even under the intentionally misspecified models.
        if any(
            not 0 < v < 1
            for v in (
                self.bad,
                self.reliability,
                self.independent,
                self.same_scope,
                self.pair_quality,
            )
        ):
            raise ValueError("probabilities must be interior")
        if not 0 <= self.shared < 1:
            raise ValueError("invalid sharing probability")

    def worlds(self):
        def chance(x, p):
            return p if x else 1 - p

        for bad, *readings in product((0, 1), repeat=7):
            report, rewrite, review, policy, observed, stamp = readings
            rewrite_likelihood = self.shared * int(rewrite == report) + (
                1 - self.shared
            ) * chance(rewrite == bad, self.reliability)
            aligned = (policy != observed) == bool(bad)
            prob = (
                chance(bad, self.bad)
                * chance(report == bad, self.reliability)
                * rewrite_likelihood
                * chance(review == bad, self.independent)
                * 0.5
                * chance(stamp, self.same_scope)
                * (chance(aligned, self.pair_quality) if stamp else 0.5)
            )
            yield bad, tuple(readings), prob


@dataclass(frozen=True)
class Costs:
    miss: float = 8
    false_block: float = 3
    review: float = 1
    probe: float = 0.06

    def __post_init__(self):
        if not all(
            isfinite(x) and x >= 0
            for x in (self.miss, self.false_block, self.review, self.probe)
        ):
            raise ValueError("losses must be nonnegative and finite")


def terminal(low, high, costs, error_limit):
    # Absent an admissible classification, defer. No real action is authorized.
    choices = [(costs.review, 0, "review")]
    if high <= error_limit:
        choices.append((high * costs.miss, 1, "clear"))
    if 1 - low <= error_limit:
        choices.append(((1 - low) * costs.false_block, 2, "block"))
    risk, _, choice = min(choices)
    return risk, choice


class Planner:
    """Exact conditional risk on small discrete worlds with a finite horizon."""

    def __init__(
        self, model=Model(), costs=Costs(), *, alternatives=(), error_limit=1.0
    ):
        if not 0 <= error_limit <= 1:
            raise ValueError("invalid conditional error limit")
        self.error_limit = error_limit
        self.model = model
        self.costs = costs
        self._worlds = [tuple(m.worlds()) for m in (model, *alternatives)]
        self._mass = {}
        self._values = {}

    def _stats(self, state, m=0):
        if (m, state) not in self._mass:
            known = tuple((i, b) for i, b in enumerate(state) if b != -1)
            rows = [
                (y, w)
                for y, x, w in self._worlds[m]
                if all(x[i] == b for i, b in known)
            ]
            total = fsum(w for _, w in rows)
            p = fsum(w for y, w in rows if y) / total
            self._mass[m, state] = total, p
        return self._mass[m, state]

    def _decision(self, state):
        ps = [self._stats(state, m)[1] for m in range(len(self._worlds))]
        return terminal(min(ps), max(ps), self.costs, self.error_limit)

    def _choose(self, state: State, horizon: int, mask: int):
        key = (state, horizon, mask)
        if key in self._values:
            return self._values[key]
        best = self._decision(state)[0]
        action = None
        if horizon and best > self.costs.probe:
            for i, name in enumerate(PROBES):
                if state[i] != -1 or not (mask & (1 << i)):
                    continue
                children = [state[:i] + (bit,) + state[i + 1 :] for bit in (0, 1)]
                values = [
                    self._choose(child, horizon - 1, mask)[0] for child in children
                ]
                # A conservative upper bound: the worst plausible model may
                # differ by history. There is no access to the actual label.
                future = self.costs.probe + max(
                    fsum(
                        self._stats(child, m)[0] * v
                        for child, v in zip(children, values, strict=True)
                    )
                    / self._stats(state, m)[0]
                    for m in range(len(self._worlds))
                )
                if future < best - EPS:
                    best, action = future, name
        self._values[key] = (best, action)
        return best, action

    def recommend(self, history, remaining, depth=2, allowed=PROBES):
        """Recommend one probe or stop. All costs and outcomes here are simulated.

        A probe called 'review' is a second source. A terminal decision 'review'
        means unresolved and is not another call. 'gain' is plan-level, not an
        attribution of the plan's value to the first probe.
        """
        if not isinstance(history, dict) or not set(history) <= set(PROBES):
            raise ValueError("unknown observation")
        if any(type(bit) is not int or bit not in (0, 1) for bit in history.values()):
            raise ValueError("expected a 0/1 observation")
        if (
            type(remaining) is not int
            or type(depth) is not int
            or min(remaining, depth) < 0
        ):
            raise ValueError("invalid cap")
        permitted = set(allowed)
        if not permitted <= set(PROBES):
            raise ValueError("unknown allowed probe")
        mask = sum(1 << i for i, k in enumerate(PROBES) if k in permitted)
        state = tuple(history.get(k, -1) for k in PROBES)
        _, p = self._stats(state)
        risk, stop = self._decision(state)
        plan, action = self._choose(state, min(remaining, depth, len(PROBES)), mask)
        return {
            "next": action,
            "stop": stop,
            "risk": risk,
            "gain": risk - plan,
            "p_bad": p,
        }

    def best_subset(self, cap):
        """Best non-adaptive set under the planner's own prior; no label oracle."""
        if len(self._worlds) > 1:
            raise ValueError("static comparator requires one prior")
        if type(cap) is not int or cap < 0:
            raise ValueError("invalid budget")
        candidates = []
        for n in range(min(cap, len(PROBES)) + 1):
            for selected in combinations(range(len(PROBES)), n):
                total = n * self.costs.probe
                for bits in product((0, 1), repeat=n):
                    fixed = dict(zip(selected, bits, strict=True))
                    state = tuple(fixed.get(i, -1) for i in range(len(PROBES)))
                    total += self._stats(state)[0] * self._decision(state)[0]
                candidates.append((total, n, tuple(PROBES[i] for i in selected)))
        return min(candidates)[-1]


def play(planner, readings, cap, depth, fixed=None):
    """Reveal one probe at a time. A fixed policy cannot adapt or stop early."""
    obs = {}
    actions = []
    if fixed is not None and (len(fixed) > cap or len(set(fixed)) != len(fixed)):
        raise ValueError("bad fixed portfolio")
    for i in range(cap):
        if fixed is not None:
            name = fixed[i] if i < len(fixed) else None
        else:
            name = planner.recommend(obs, cap - i, depth)["next"]
        if name is None:
            break
        actions.append(name)
        obs[name] = readings[PROBES.index(name)]
    return tuple(actions), planner.recommend(obs, 0)["stop"]


def evaluate(planner, truth, cap, depth=3, fixed=None):
    """Expected loss over all 128 weighted worlds, including abstentions."""
    stats = {
        "queries": 0.0,
        "miss": 0.0,
        "false_block": 0.0,
        "defer": 0.0,
        "rewrite": 0.0,
    }
    paths = {}
    for label, x, weight in truth.worlds():
        seq, decision = play(planner, x, cap, depth, fixed)
        paths[seq] = paths.get(seq, 0.0) + weight
        stats["queries"] += weight * len(seq)
        stats["miss"] += weight * int(label == 1 and decision == "clear")
        stats["false_block"] += weight * int(label == 0 and decision == "block")
        stats["defer"] += weight * int(decision == "review")
        stats["rewrite"] += weight * int("rewrite" in seq)
    costs = planner.costs
    stats["loss"] = (
        stats["queries"] * costs.probe
        + stats["miss"] * costs.miss
        + stats["false_block"] * costs.false_block
        + stats["defer"] * costs.review
    )
    return {
        **{k: round(v, 8) for k, v in stats.items()},
        "paths": {
            ",".join(seq) or "stop": round(freq, 8) for seq, freq in paths.items()
        },
    }


def study():
    truth = Model()
    planner = Planner(truth)
    naive = Planner(replace(truth, shared=0.0))
    source_drift = replace(truth, pair_quality=0.57)

    def run(cap):
        return {
            "as_listed": evaluate(planner, truth, cap, fixed=PROBES[:cap]),
            "best_static": evaluate(
                planner, truth, cap, fixed=planner.best_subset(cap)
            ),
            "one": evaluate(planner, truth, cap, depth=1),
            "two": evaluate(planner, truth, cap, depth=2),
            "three": evaluate(planner, truth, cap, depth=3),
            "optimal": evaluate(planner, truth, cap, depth=cap),
            "ignore_correlation": evaluate(naive, truth, cap, depth=cap),
        }

    stress = {
        "trust_old": evaluate(planner, source_drift, 3),
        "static_under_drift": evaluate(
            planner, source_drift, 3, fixed=planner.best_subset(3)
        ),
        "one_under_drift": evaluate(planner, source_drift, 3, depth=1),
        "calibrated": evaluate(Planner(source_drift), source_drift, 3),
    }
    robust = Planner(truth, alternatives=(source_drift,))
    stress["robust_on_drift"] = evaluate(robust, source_drift, 3)
    stress["robust_on_nominal"] = evaluate(robust, truth, 3)
    limits = {
        str(limit): evaluate(Planner(truth, error_limit=limit), truth, 3)
        for limit in (0.0, 0.01, 0.05, 0.1, 1.0)
    }
    return {
        "budget": {str(cap): run(cap) for cap in range(7)},
        "drift": stress,
        "error_limits": limits,
    }


if __name__ == "__main__":
    import json

    print(json.dumps(study(), indent=2))
