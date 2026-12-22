"""Deterministic synthetic benchmark. Run from the repository root."""

import json
from collections import Counter, defaultdict
from dataclasses import replace

from .policy import STOP, Bank, Plan, fit, leaders, propose, request, transfer, validate
from .world import ACTIONS, AUDIT, CHALLENGE, CHECK, FIT, REST, SIM, TEST, Rig, cards


def references(
    rig: Rig, offsets, permits: Plan | None = None, *, coupled=False
) -> Bank:
    """Only the host handles cards. A restricted audit sees its prescribed view."""
    bank = defaultdict(list)
    for card in cards(offsets):
        if coupled and card.inks[0] != card.inks[1]:
            continue
        for goal in (0, 1):
            key = (rig.front(card), goal)
            views = (
                ACTIONS + (REST,) if permits is None else permits.get(key, STOP).views
            )
            frame = {v: rig.read(card, v) for v in views}
            bank[key].append((frame, card.truth(goal)))
    return dict(bank)


def signature(rig: Rig, offsets):
    """All anonymous views jointly, without the target labels."""
    counts = defaultdict(Counter)
    for card in cards(offsets):
        counts[rig.front(card)][rig.measure(card, ACTIONS)] += 1
    return dict(counts)


def score(rig: Rig, plan: Plan) -> dict[str, int]:
    correct = wrong = unknown = forced = reads = 0
    for card in cards(TEST):
        for goal in (0, 1):
            rule = plan.get((rig.front(card), goal), STOP)
            answer = rule.predict(rig.measure(card, rule.views))
            reads += len(rule.views)
            truth = card.truth(goal)
            if answer is None:
                unknown += 1
            elif answer == truth:
                correct += 1
            else:
                wrong += 1
            forced += (0 if answer is None else answer) == truth
    return {
        "correct": correct,
        "wrong": wrong,
        "unknown": unknown,
        "forced_correct": forced,
        "reads": reads,
    }


def experiment(simulator: Rig, reference: Rig, evaluation: Rig):
    old = propose(references(simulator, SIM), ACTIONS)["active"]
    learn = references(reference, FIT)
    checks = references(reference, CHECK)
    local = {
        name: validate(plan, checks, keep_attempts=name != "active")
        for name, plan in propose(learn, ACTIONS).items()
    }
    passive = {k: fit(rows, (REST,) * len(ACTIONS)).rule for k, rows in learn.items()}
    local["repeat_front"] = validate(passive, checks, keep_attempts=True)

    audit = references(reference, AUDIT, permits=old)
    veto, guarded = transfer(old, audit, local["active"], learn.keys())
    _, no_labels = transfer(old, None, {}, learn.keys())
    prior = signature(simulator, SIM)
    fresh = signature(reference, AUDIT)
    distribution_gate = {
        k: rule for k, rule in old.items() if prior[k[0]] == fresh.get(k[0])
    }
    plans = {
        **local,
        "trust_sim": old,
        "joint_gate": distribution_gate,
        "veto_only": veto,
        "audited_repair": guarded,
        "no_label_abstain": no_labels,
    }
    accepted = sum(bool(rule.decode) for rule in veto.values())
    available = sum(bool(rule.decode) for rule in guarded.values())
    return {
        "same_unlabelled_joint": prior == fresh,
        "audit": {
            "kept": accepted,
            "rebuilt": available - accepted,
            "unsupported": len(learn) - available,
        },
        "scores": {name: score(evaluation, plan) for name, plan in plans.items()},
    }


def coupled_references(rig: Rig):
    """A blind spot in independent checks that share the training correlation."""
    learn = references(rig, FIT, coupled=True)
    check = references(rig, CHECK, coupled=True)
    pool = references(rig, CHALLENGE)
    plans = defaultdict(dict)
    queries = Counter()
    ties = 0
    for k, rows in learn.items():
        rules = leaders(rows, ACTIONS)
        ties += len(rules) > 1
        plans["first"][k] = rules[0] if rules else STOP
        plans["unique_only"][k] = rules[0] if len(rules) == 1 else STOP
        for name, disagree in (("agreement", False), ("disagreement", True)):
            i = request(rules, [frame for frame, _ in pool[k]], disagreement=disagree)
            updated = rows
            if i is not None:
                updated = [*rows, pool[k][i]]
                queries[name] += 1
            new = leaders(updated, ACTIONS)
            plans[name][k] = new[0] if new else STOP
    return {
        "ties": ties,
        "extra_labels": dict(queries),
        "pool_cards": sum(1 for _ in cards(CHALLENGE)),
        "scores": {
            name: score(rig, validate(plan, check)) for name, plan in plans.items()
        },
    }


def worlds(base):
    swap = replace(
        base, positions=tuple(-x if abs(x) == 16 else x for x in base.positions)
    )
    invert = replace(base, inverted=True)
    shut = replace(base, sealed=True)
    unseen = replace(base, glyphs=("u", "r", "q", "e"))
    return {
        "stable": (base, base),
        "partial_rewire": (swap, swap),
        "inverted": (invert, invert),
        "sealed": (shut, shut),
        "new_cues": (unseen, unseen),
        "inverted_after_audit": (base, invert),
    }


def run(seed=71207):
    base = Rig.shuffled(seed)
    return {
        "kind": "synthetic_finite_enumeration",
        "seed": seed,
        "tasks_per_world": 2 * sum(1 for _ in cards(TEST)),
        "cards_per_split": {
            split: sum(1 for _ in cards(offsets))
            for split, offsets in {
                "sim": SIM,
                "audit": AUDIT,
                "fit": FIT,
                "check": CHECK,
                "test": TEST,
            }.items()
        },
        "coupled_references": coupled_references(base),
        "worlds": {
            name: experiment(base, reference, evaluation)
            for name, (reference, evaluation) in worlds(base).items()
        },
    }


if __name__ == "__main__":
    print(json.dumps(run(), sort_keys=True, separators=(",", ":")))
