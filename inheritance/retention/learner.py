"""A fresh interpreter receives only the chosen memory and current desk replies."""

import json
from itertools import combinations

# Each message is five Boolean flags. For a group, (intersection, union)
# represents every column's state. A representative uses one or two messages.
PROFILES = tuple((a, b) for a in range(32) for b in range(32) if a & b == a)
ALL = (1 << len(PROFILES)) - 1


def signature(fn):
    return sum(1 << i for i, (a, b) in enumerate(PROFILES) if fn(a, b))


def atoms():
    for flag in range(5):
        bit = 1 << flag
        yield signature(lambda a, b, m=bit: b & m)
        yield signature(lambda a, b, m=bit: (a ^ b) & m)


def language(parts):
    """All positive read-once AND / OR formulas on one to three distinct atoms."""
    out = set(parts)
    for a, b in combinations(parts, 2):
        out.update((a & b, a | b))
    for a, b, c in combinations(parts, 3):
        out.update((a & b & c, a | b | c))
        for x, y, z in ((a, b, c), (b, c, a), (c, a, b)):
            out.update((x & (y | z), x | (y & z)))
    return out


def column(xs):
    a = b = xs[0]
    for x in xs[1:]:
        a &= x
        b |= x
    return PROFILES.index((a, b))


def split(live, preferred):
    """First discriminate among imported combinations, then the entire language."""

    def rank(i):
        def balance(choices):
            n = sum((p >> i) & 1 for p in choices)
            return min(n, len(choices) - n)

        return balance(preferred), balance(live)

    i = max(range(len(PROFILES)), key=rank)
    a, b = PROFILES[i]
    return [a] if a == b else [a, b]


def snapshot(live, calls):
    yes = no = ALL if live else 0
    for p in live:
        yes &= p
        no &= ~p
    return {"calls": calls, "left": len(live), "yes": yes, "no": no}


def learn(memory, ask, choose=split):
    if "whole" in memory:
        live = {memory["whole"]}
    else:
        live = language(tuple(atoms()))
    inherited = language(memory.get("parts", []))
    if memory.get("restricted"):
        live = inherited.copy()

    def update(xs, answer):
        i = column(xs)
        live.difference_update({p for p in live if ((p >> i) & 1) != answer})

    for xs, answer in memory.get("stale", []):
        update(xs, answer)

    pending = list(memory.get("recheck", []))
    calls = 0
    stages = {}
    while True:
        if calls in (4, 8):
            stages[str(calls)] = snapshot(live, calls)
        if len(live) <= 1 and not pending:
            break
        question = (
            pending.pop(0)
            if pending
            else choose(frozenset(live), frozenset(inherited & live))
        )
        update(question, ask(question))
        calls += 1
    stages["end"] = snapshot(live, calls)
    for limit in ("4", "8"):
        stages.setdefault(limit, stages["end"])
    return stages


def ask(xs):
    print(json.dumps({"ask": xs}), flush=True)
    return json.loads(input())


if __name__ == "__main__":
    print(json.dumps({"commit": learn(json.loads(input()), ask)}))
