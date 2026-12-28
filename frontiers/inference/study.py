"""Deterministic cross-world and revocation stress tests. No model calls."""

import json
from collections import Counter
from random import Random

from .engine import Engine, Fact, Rule


def closure(facts, rules, active, world):
    """Independent least fixed point by scanning every rule until stable."""
    true = {
        f.atom
        for f in facts
        if f.key in active and (world is None or f.worlds is None or world in f.worlds)
    }
    while True:
        new = {r.head for r in rules if all(atom in true for atom in r.body)}
        if new <= true:
            return true
        true.update(new)


def system(n):
    facts = []
    rules = []
    for i in range(n):
        # Either direct or secondary validation may establish an input.
        # The feedback pair must lose its conclusions after its final seed goes.
        facts.extend(
            [
                Fact(f"{i}-a", f"a{i}", ("A",)),
                Fact(f"{i}-b", f"a{i}", ("B",)),
                Fact(f"{i}-both", f"a{i}"),
                Fact(f"{i}-second", f"second{i}"),
                Fact(f"{i}-left", f"b{i}", ("A",)),
                Fact(f"{i}-right", f"b{i}", ("B",)),
                Fact(f"{i}-bad", f"bad{i}"),
            ]
        )
        rules.extend(
            [
                Rule(f"x{i}", (f"a{i}",)),
                Rule(f"x{i}", (f"second{i}",)),
                Rule(f"x{i}", (f"y{i}",)),
                Rule(f"y{i}", (f"x{i}",)),
                Rule(f"ok{i}", (f"y{i}", f"b{i}")),
                Rule(f"!ok{i}", (f"bad{i}",)),
            ]
        )
    rules.append(Rule("all", tuple(f"ok{i}" for i in range(n))))
    return facts, rules


def stream(n=24, rounds=512, seed=718, width=1):
    facts, rules = system(n)
    worlds = ("A", "B")
    engine = Engine(facts, rules, worlds)
    rng = Random(seed)
    keys = [f.key for f in facts]
    active = {k for k in keys if rng.random() < 0.5}
    engine.update(add=active)
    stats = Counter()
    for _ in range(rounds):
        changes = set(rng.sample(keys, width))
        stats["incremental_rule_checks"] += engine.update(
            add=changes - active, remove=changes & active
        )["rule_checks"]
        active ^= changes
        # Rebuild from an empty graph and the current active roots. Count sweeps with
        # the same evaluator as the delta path. The oracle below is independent.
        rebuilt = Engine(facts, rules, worlds)
        stats["rebuild_rule_checks"] += rebuilt.update(add=active)["rule_checks"]
        merged = closure(facts, rules, active, None)
        by_world = {w: closure(facts, rules, active, w) for w in worlds}
        for a, mask in engine.truth.items():
            for world, bit in engine.bits.items():
                if (
                    bool(mask & bit) != (a in by_world[world])
                    or rebuilt.truth[a] != mask
                ):
                    raise RuntimeError((a, world, changes))
                stats["atom_world_checks"] += 1
        for i in range(n):
            target = f"ok{i}"
            allow = all(
                target in s and "!" + target not in s for s in by_world.values()
            )
            if (engine.verdict(target) == "supported") != allow:
                raise RuntimeError("verdict mismatch")
            pooled = target in merged and "!" + target not in merged
            stats["decisions"] += 1
            stats["gold_pass"] += int(allow)
            stats["pooled_false_pass"] += int(pooled and not allow)
            stats["pooled_impossible_in_any_world"] += int(
                pooled and all(target not in s for s in by_world.values())
            )
            stats["missed_conflict_if_ignore_negative"] += int(
                not allow and all(target in s for s in by_world.values())
            )
    return dict(stats)


def stress():
    return {str(width): stream(width=width) for width in (1, 16, 168)}


def width_test(limit=64):
    out = []
    for n in [4, 6, 7, 12, 25]:
        facts = [Fact(f"{i}-{k}", f"x{i}") for i in range(n) for k in "ab"]
        engine = Engine(
            facts, [Rule("goal", tuple(f"x{i}" for i in range(n)))], limit=limit
        )
        engine.update(add=[f.key for f in facts])
        out.append((n, 2**n, engine.status("goal", "default"), engine.verdict("goal")))
    return out


if __name__ == "__main__":
    print(json.dumps({"updates": stress(), "fanout": width_test()}, indent=2))
