"""Where should an independent review look first? Synthetic counterexamples."""

from itertools import product

from .engine import Engine, Fact, Rule


def report_graph(n, shared):
    facts = [Fact(f"r{i}", f"report{i}") for i in range(n)]
    rules = []
    if shared:
        facts.append(Fact("source", "source"))
    for i in range(n):
        if not shared:
            facts.append(Fact(f"s{i}", f"source{i}"))
        rules.append(Rule("yes", ("source" if shared else f"source{i}", f"report{i}")))
    return Engine(facts, rules, limit=1024), [f.key for f in facts]


def pilot():
    out = {}
    for shared in (True, False):
        engine, keys = report_graph(9, shared)
        engine.update(add=keys)
        paths = engine.supports("yes", "default")
        cuts = engine.challenge("yes", "default")
        size = len(cuts[0])
        # Reversible withdrawal only on the synthetic fixture.
        engine.update(remove=cuts[0])
        after = engine.status("yes", "default")
        engine.update(add=cuts[0])
        out["shared" if shared else "separate"] = {
            "paths": len(paths),
            "minimum": size,
            "alternatives": len(cuts),
            "after": after,
        }

    worlds = ("00", "01", "10", "11")
    questions = {f"read{i}": (1, {w: {w[i]} for w in worlds}) for i in (0, 1)}
    split = resolved = 0
    for labels in product((False, True), repeat=4):
        if len(set(labels)) == 1:
            continue
        split += 1
        facts = [
            Fact(w, "check" if label else "!check", (w,))
            for w, label in zip(worlds, labels, strict=True)
        ]
        engine = Engine(facts, [], worlds)
        engine.update(add=worlds)
        resolved += int(engine.ask("check", questions) is not None)
    out["two_bits"] = {"splits": split, "one_bit_sufficient": resolved}
    return out


if __name__ == "__main__":
    print(pilot())
