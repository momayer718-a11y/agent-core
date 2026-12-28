"""Four generations of lamp controllers, judged outside the learner."""

import json
from functools import cache
from itertools import combinations, permutations, product
from statistics import median

from .machine import PROBES, TAGS, Plan, construct, execute, infer, synthesize

# A source coordinate reads the indicated destination axis. Capitals invert it.
A, B, C = "zyx", "Zyx", "XyZ"
VIEWS = tuple(
    "".join(axis.upper() if reverse else axis for axis, reverse in zip(order, signs))
    for order in permutations("xyz")
    for signs in product((False, True), repeat=3)
)
FINAL = tuple(view for view in VIEWS if view not in {"xyz", A, B, C})
HOLDOUT = tuple(mask for mask in range(256) if mask not in PROBES)
LIMITS = (128, 1024, 8192, 65536, None)


def examples(view: str) -> tuple[int, ...]:
    return tuple(
        PROBES["xyz".index(axis.lower())] ^ (255 if axis.isupper() else 0)
        for axis in view
    )


@cache
def truth(view: str, frame: int) -> int:
    """Push each lit source point to its geometric destination."""
    result = 0
    for point in range(8):
        if frame & (1 << point):
            destination = 0
            for i, axis in enumerate(view):
                bit = ((point >> i) & 1) ^ axis.isupper()
                destination |= bit << "xyz".index(axis.lower())
            result |= 1 << destination
    return result


@cache
def check(view: str, moves: str) -> None:
    for frame in HOLDOUT:
        actual = execute(moves, frame)
        if actual != truth(view, frame):
            raise ValueError(f"rejected {view=} {frame=} {actual=}")


@cache
def frontier(text: str = "", views: tuple[str, ...] = VIEWS) -> dict[str, Plan]:
    """Batch only to avoid repeated computation. Distances are single-run counts."""
    goals = {v: infer(examples(v)) for v in views}
    plans = synthesize(set(goals.values()), text)
    return {view: plans[goal] for view, goal in goals.items()}


def handoff(name: str, view: str, plan: Plan, answers: bool) -> str:
    check(view, plan.moves)
    if answers:
        # Rebuild a program using only the three old output masks.
        observations = tuple(execute(plan.moves, mask) for mask in PROBES)
        plan = construct(infer(observations))
        check(view, plan.moves)
    return plan.save(name)


def run(
    keep_a: bool = True, limit: int | None = None, answers: bool = False
) -> dict[str, Plan]:
    """A has already finished. Each successor sees at most one predecessor."""
    text = handoff("A", A, frontier("", (A,))[A], answers) if keep_a else ""
    accepted = {}
    for name, view in (("B", B), ("C", C)):
        proposal = frontier(text, (view,))[view]
        if limit is not None and proposal.trials > limit:
            text = ""
            continue
        text = handoff(name, view, proposal, answers)
        accepted[view] = proposal
    for view, proposal in frontier(text, FINAL).items():
        if limit is None or proposal.trials <= limit:
            check(view, proposal.moves)
            accepted[view] = proposal
    return accepted


def trace(plan: Plan) -> dict:
    return {
        "program": plan.source,
        "expanded": plan.moves,
        "physical_moves": len(plan.moves),
        "search_edges": plan.trials,
    }


def summary(plans: dict[str, Plan]) -> dict:
    answers = {v: plans[v] for v in FINAL if v in plans}
    for view, plan in answers.items():
        check(view, plan.moves)
    return {
        "D_solved": len(answers),
        "D_uses_inherited": sum(
            any(op.isupper() for op in p.source) for p in answers.values()
        ),
        "D_holdout_correct": len(answers) * len(HOLDOUT),
        "D_total_moves": sum(len(p.moves) for p in answers.values()),
        "D_total_search_edges": sum(p.trials for p in answers.values()),
    }


def unrelated_macros(reference: int, baseline: int) -> dict:
    """Replace C with each possible single transposition, all off-curriculum."""
    swaps = {}
    for i, j in combinations(TAGS, 2):
        goal = bytearray(TAGS)
        goal[i], goal[j] = goal[j], goal[i]
        swaps[bytes(goal)] = (i, j)
    plans = synthesize(set(swaps))
    edges = []
    for goal, (i, j) in swaps.items():
        plan = plans[goal]
        for frame in HOLDOUT:
            different = ((frame >> i) ^ (frame >> j)) & 1
            expected = frame ^ ((different << i) | (different << j))
            if execute(plan.moves, frame) != expected:
                raise ValueError("unverified control macro")
        outcome = summary(frontier(plan.save("P"), FINAL))
        edges.append(outcome["D_total_search_edges"])
    return {
        "count": len(edges),
        "fewer_edges_than_C": sum(x < reference for x in edges),
        "fewer_edges_than_fresh": sum(x < baseline for x in edges),
        "D_edges_min_median_max": [min(edges), median(edges), max(edges)],
    }


def comparison(one: dict, other: dict) -> dict:
    return {
        "fewer_edges": sum(one[v].trials < other[v].trials for v in other),
        "more_edges": sum(one[v].trials > other[v].trials for v in other),
        "longer_execution": sum(len(one[v].moves) > len(other[v].moves) for v in other),
        "same_execution_length": sum(
            len(one[v].moves) == len(other[v].moves) for v in other
        ),
    }


def stress(text: str) -> dict:
    """Distribution shift from cube orientations to all eight-slot permutations."""
    goals = {bytes(order) for order in permutations(TAGS)}
    fresh = synthesize(goals)
    inherited = synthesize(goals, text)
    return {
        "goals": len(goals),
        "fresh_reached": len(fresh),
        "inherited_reached": len(inherited),
        "fresh_edges": sum(p.trials for p in fresh.values()),
        "inherited_edges": sum(p.trials for p in inherited.values()),
        **comparison(inherited, fresh),
    }


def ambiguity() -> dict:
    # Suppress the x calibration probe. More search cannot supply its outcome.
    possible = [v for v in VIEWS if examples(v)[1:] == examples("xyz")[1:]]
    return {
        "same_two_answers": examples("xyz")[1:],
        "possible_orientations": possible,
        "different_outputs_on_frame_1": {v: truth(v, 1) for v in possible},
    }


def study() -> dict:
    fresh = frontier()
    for view in (A, B, C):
        check(view, fresh[view].moves)
    chain = run()
    no_a = run(keep_a=False)
    rebuilt = run(answers=True)
    direct = {v: construct(infer(examples(v))) for v in VIEWS}
    witness = "Xyz"
    trace_views = (B, C, witness)
    limits = []
    for limit in LIMITS:
        row = {"per_problem_edges": limit}
        for arm, results in (
            (
                "fresh",
                {v: p for v, p in fresh.items() if limit is None or p.trials <= limit},
            ),
            ("drop_A_replan", run(False, limit)),
            ("inherit", run(True, limit)),
        ):
            result = summary(results)
            row[arm] = {
                "B": B in results,
                "C": C in results,
                "D": result["D_solved"],
                "D_moves_on_solved": result["D_total_moves"],
            }
        limits.append(row)
    full = {
        name: summary(plans)
        for name, plans in (
            ("fresh", fresh),
            ("inherit", chain),
            ("drop_A_replan", no_a),
            ("answers_to_programs", rebuilt),
            ("construct_directly", direct),
        )
    }
    return {
        "A": trace(fresh[A]),
        "trace_views": trace_views,
        "holdout_frames_per_goal": len(HOLDOUT),
        "D_goals": len(FINAL),
        "traces_B_C_D": {
            name: [trace(plans[v]) for v in trace_views]
            for name, plans in (
                ("fresh", fresh),
                ("inherit", chain),
                ("drop_A_replan", no_a),
                ("answers_to_programs", rebuilt),
            )
        },
        "limits_B_C_D": limits,
        "full": full,
        "unrelated_D_macros": unrelated_macros(
            full["inherit"]["D_total_search_edges"],
            full["fresh"]["D_total_search_edges"],
        ),
        "D_vs_fresh": comparison(chain, {v: fresh[v] for v in FINAL}),
        "all_permutations_search_only": stress(chain[C].save("C")),
        "lost_observation": ambiguity(),
    }


if __name__ == "__main__":
    print(json.dumps(study(), indent=2, sort_keys=True))
