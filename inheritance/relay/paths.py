"""Does the fourth generation need further *questions* or just prior results?"""

import json
from collections import Counter
from itertools import product

from agent_core import sha
from invention.methods import oak
from invention.trial import queries

from . import bridge, extension, repair, successor
from . import schedule_truth as check
from .run import Trace
from .worlds import Goal, World, families


def twins():
    """A difference that the first two calls, including all receipts, cannot expose."""
    g = Goal(tuple("ABCD"), (1, 2, 3, 4), 0, ("E", "W"), 1)
    return (World(g, ((1, 10), (1, 8))), World(g, ((1, 10), (8,))))


def same_answers():
    g = Goal(tuple("ABC"), (1, 3, 4), 0, ("E", "W"), 1)
    return (World(g, ((1, 4), (3, 6))), World(g, ((1, 4), (6,))))


class Memory:
    """Reuse only within one authorized synthetic source, for this execution."""

    def __init__(self, tape, policy):
        self.tape = tape
        self.policy = policy
        self.readings = {}

    def prior(self, v, q):
        if (v, q) in self.readings:
            return self.readings[v, q]
        if self.policy == "implication":
            if q == 0:
                return False
            for (hall, x), bad in self.readings.items():
                if hall == v and (q & x == x if bad else q & x == q):
                    return bad
        return None

    def ask(self, v, batch):
        if self.policy == "none":
            return self.tape.ask(v, batch)
        g = self.tape.world.goal
        qs = queries(batch, g.index)
        pending = list(dict.fromkeys(q for q in qs if self.prior(v, q) is None))
        if pending:
            replies = self.tape.ask(v, [g.names(mask) for mask in pending])
            for q, bad in zip(pending, replies, strict=True):
                self.readings[v, q] = bad
        return tuple(self.prior(v, q) for q in qs)


def investigate(world, policy="none", *, show=False):
    g = world.goal
    t = Trace(world)
    memory = Memory(t, policy)
    prompts = []

    def discover(*args):
        t.discoveries += 1
        return oak.solve(*args)

    def fix(*args):
        t.fixes += 1
        return repair.repair(*args, discover)

    def tour(items, prices, protected, venues, k, ask):
        result = successor.tour(items, prices, protected, venues, k, ask, fix)
        if prices != dict(zip(g.items, g.values, strict=True)):
            raise AssertionError("expected unmodified prices")
        prompts.append(
            {
                "k": k,
                "keep": sorted(protected),
                "cancel": sorted(result),
                "readings": len(t.rows),
            }
        )
        return result

    solution = bridge.schedule(*g.inputs(), memory.ask, extension.extend, tour)
    # Initial default calls go up to and including the first unreachable level.
    n = len(solution["steps"]) + int(solution["first_impossible"] is not None)
    if [p["k"] for p in prompts[:n]] != list(range(g.k, g.k + n)) or any(
        p["keep"] != sorted(g.names(g.protected)) for p in prompts[:n]
    ):
        raise AssertionError("initial trace changed")
    old = t.rows[: prompts[n - 1]["readings"]]
    if solution != check.score(world):
        raise AssertionError(("wrong schedule", world, solution))
    status = check.judge(g, t.rows, solution)
    initial = check.judge(g, old, solution)
    if status not in ("unknown", "proved") or initial not in ("unknown", "proved"):
        raise AssertionError("observation disagrees with reference")
    result = {
        "proved": int(status == "proved"),
        "base_proved": int(initial == "proved"),
        "extra_questions": len(prompts) - n,
        "paid_groups": len(t.rows),
        "base_groups": len(old),
        "tour_calls": len(prompts),
        "repair_calls": t.fixes,
        "oak_calls": t.discoveries,
        "all_four": int(t.discoveries > 0),
        "replanned": int(solution["peak_regret"] not in (None, 0)),
    }
    if show:
        result.update(
            schedule=solution,
            questions=prompts,
            prefix_digest=sha(old),
            first_observations=old,
            complete=t.rows,
        )
    return result


def pair_report(pair):
    a, b = [investigate(w, show=True) for w in pair]
    for result in (a, b):
        if result["proved"] != 1:
            raise AssertionError("defective witness")
    return {
        "same_answers": [p["cancel"] for p in a["questions"][:2]]
        == [p["cancel"] for p in b["questions"][:2]],
        "same_observations": a["first_observations"] == b["first_observations"],
        "different_decisions": a["schedule"] != b["schedule"],
        "scenes": [a, b],
    }


def cohort(scenes):
    totals = {p: Counter() for p in ("none", "exact", "implication")}
    n = 0
    for world in scenes:
        n += 1
        for policy, counts in totals.items():
            counts.update(investigate(world, policy))
    return {"cases": n, **totals}


def ties():
    # A broken interface can preserve the optimum price and lose a future option.
    w = World(Goal(tuple("AB"), (1, 1), 0, ("east", "west"), 1), ((3,), (2,)))
    results = {}

    def fix(*args):
        return repair.repair(*args, oak.solve)

    for mode in ("all", "reverse", "first"):
        t = Trace(w)

        def third(*args, mode=mode):
            result = successor.tour(*args, fix)
            if mode == "first":
                return result[:1]
            return result[::-1] if mode == "reverse" else result

        plan = bridge.schedule(*w.goal.inputs(), t.ask, extension.extend, third)
        results[mode] = {"plan": plan, "verdict": check.judge(w.goal, t.rows, plan)}
    return results


def study():
    g = Goal(tuple("ABC"), (1, 3, 4), 0, ("E", "W"), 1)
    return {
        "ties": ties(),
        "same_answers": pair_report(same_answers()),
        "same_tapes": pair_report(twins()),
        "sample": cohort([check.commitment(), *check.schedules()]),
        "all_pairs": cohort(
            World(g, rules) for rules in product(families(3), repeat=2)
        ),
    }


if __name__ == "__main__":
    print(json.dumps(study(), sort_keys=True, indent=2))
