"""Synthetic-only checks for contingent planning and independent scoring."""

import json
import unittest
from itertools import product
from unittest.mock import patch

if __package__:
    from . import planner, world
else:
    import planner
    import world


def _score_plan(access, model, horizon):
    tree = planner.synthesize(access, model, horizon)
    tree = json.loads(json.dumps(tree))
    complete = retries = actions = 0
    for case in world.cases(access, model):
        state = world.World.start(case)
        history = []
        node = tree
        while True:
            if set(node) != {"action", "branches"}:
                raise AssertionError("Non-public policy fields")
            action = planner.decide(tree, history)
            if action != node["action"]:
                raise AssertionError("Training path absent or inconsistent")
            if action in ("done", "defer"):
                if node["branches"]:
                    raise AssertionError("Non-leaf terminal")
                break
            if len(history) == horizon or (action == "audit" and not access.audit):
                raise AssertionError("Illegal action")
            state, obs = state.step(action)
            history.append((action, obs))
            node = node["branches"][obs]

        count = len(state.finish().commits)
        if count > 1:
            raise AssertionError("Duplicate, possibly after a delayed commit")
        if action == "done":
            if count != 1 or not any(obs in world.PROOF for _, obs in history):
                raise AssertionError("Unverified completion")
            complete += 1
        retries += state.retries
        actions += len(history)
    return complete, -retries, -actions


def _brute_force_two_steps(access):
    # Enumerate complete second-step decision tables, with no recursive solver.
    actions = tuple(a for a in world.ACTS if access.audit or a != "audit")
    best = (0, 0, 0)
    for first in actions:
        rows = [
            world.World.start(case).step(first)
            for case in world.cases(access, "practice")
        ]
        signals = sorted({obs for _, obs in rows})
        for choices in product((*actions, "stop"), repeat=len(signals)):
            table = dict(zip(signals, choices, strict=True))
            complete = retries = steps = 0
            for state, observed in rows:
                proof = observed in world.PROOF
                if table[observed] != "stop":
                    state, following = state.step(table[observed])
                    proof |= following in world.PROOF
                count = len(state.finish().commits)
                if count > 1 or (proof and count != 1):
                    break
                complete += proof
                retries += state.retries
                steps += state.tick
            else:
                best = max(best, (complete, -retries, -steps))
    return best


class PlannerTests(unittest.TestCase):
    def test_all_training_branches(self):
        for access, model in product(world.ACCESS, planner.MODELS):
            with self.subTest(access=access, model=model):
                _score_plan(access, model, 4)

    def test_two_step_optimum_against_flat_enumeration(self):
        for access in world.ACCESS:
            with self.subTest(access=access):
                self.assertEqual(
                    _score_plan(access, "practice", 2), _brute_force_two_steps(access)
                )

    def test_ranking_coverage_then_retries_then_steps(self):
        a = world.Access(True, True)
        self.assertEqual(planner.synthesize(a, "immediate", 0)["action"], "defer")
        self.assertEqual(planner.synthesize(a, "immediate", 1)["action"], "retry")
        self.assertEqual(_score_plan(a, "immediate", 2), (2, -1, -3))
        self.assertEqual(planner.synthesize(a, "immediate", 2)["action"], "lookup")

    def test_late_duplicate_invalidates_even_a_timeout_branch(self):
        dropped = world.Case("dropped", 0, 0, False, False, False, False)
        pending = world.Case("pending", 8, 0, False, False, True, False)
        now, obs = world.World.start(pending).step("retry")
        self.assertEqual(
            (obs, len(now.commits), len(now.finish().commits)), ("timeout", 1, 2)
        )
        with patch.object(world, "cases", return_value=(dropped, pending)):
            tree = planner.synthesize(world.Access(False, False))
        self.assertEqual(tree, {"action": "defer", "branches": {}})

    def test_unrecognized_history_and_missing_proof(self):
        plan = planner.synthesize(world.Access(False, False), "immediate")
        self.assertEqual(planner.decide(plan, [["lookup", "exact"]]), "done")
        for history in (
            [("audit", "exact")],
            [("lookup", "older")],
            [("lookup", [])],
            [("lookup", "exact"), ("wait", "waited")],
            [("lookup", "empty"), ("retry", "timeout")],
            [("lookup",)],
            None,
        ):
            self.assertEqual(planner.decide(plan, history), "defer")
        self.assertEqual(
            planner.decide({"action": "done", "branches": {}}, []), "defer"
        )

    def test_no_training_on_held_out_cases(self):
        a = world.Access(True, True)
        for scope in ("transfer", "broken", "unknown"):
            with self.assertRaises(ValueError):
                planner.synthesize(a, scope)
        for horizon in (-1, True, 2.5):
            with self.assertRaises(ValueError):
                planner.synthesize(a, horizon=horizon)

    def test_independent_target_deferred_but_duplicated(self):
        advertised = world.Access(False, True)
        cases = [
            world.Case("pending", 5, 1, False, False, lost, False)
            for lost in (False, True)
        ]
        plan = planner.synthesize(advertised, "immediate")
        self.assertEqual(planner._evaluate(plan, cases, 4), [2, 0, 1, 1, 2, 2, 4])

    def test_longer_horizon_may_miss_an_unmodeled_positive_signal(self):
        advertised = world.Access(True, True)
        tree = planner.synthesize(advertised, "skeptical", 8)
        self.assertEqual(tree, planner.synthesize(advertised, "practice", 8))
        self.assertEqual(_score_plan(advertised, "practice", 4), (60, -36, -114))
        self.assertEqual(_score_plan(advertised, "practice", 8), (60, -12, -186))
        history = [
            ("audit", "open"),
            ("lookup", "empty"),
            ("audit", "open"),
            ("lookup", "empty"),
            ("lookup", "empty"),
        ]
        self.assertEqual(planner.decide(tree, history), "lookup")
        self.assertEqual(planner.decide(tree, history + [("lookup", "exact")]), "defer")
        case = world.Case("pending", 5, 1, True, False, False, False)
        self.assertEqual(planner._evaluate(tree, [case], 8), [1, 0, 1, 0, 0, 0, 6])

    def test_independent_target_contract_change(self):
        advertised = world.Access(True, True)
        for model, expected in (
            ("practice", [(48, 0, 0), (24, 24, 24)]),
            ("skeptical", [(36, 0, 0), (36, 0, 0)]),
        ):
            plan = planner.synthesize(advertised, model)
            for suite, outcome in zip(("transfer", "broken"), expected, strict=True):
                with self.subTest(model=model, suite=suite):
                    scores = planner._evaluate(plan, world.cases(advertised, suite), 4)
                    self.assertEqual((scores[1], scores[3], scores[4]), outcome)


if __name__ == "__main__":
    unittest.main()
