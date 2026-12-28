"""Find a small, checkable reason for requesting an aggregate observation.
The deadline semantics and permitted family of row reductions are provided.
"""

from itertools import product

INPUTS = tuple(product((False, True), repeat=5))


def relevant(ticket, flags):
    now, events = ticket
    deadline = 10 + min(t for k, t in events if k == "C")
    if now <= deadline or any(k == "H" and t <= deadline for k, t in events):
        return None
    return tuple(
        f for (k, t), f in zip(events, flags, strict=True) if k == "A" and t <= deadline
    )


def example(*xs):
    return (98, (("C", 84),) + tuple(("A", 86 + 3 * i) for i in range(len(xs)))), (
        None,
        *xs,
    )


def impossible(facts):
    # A one-bit encoding that distinguishes two singleton outcomes must give
    # identical codes to messages with identical singleton outcomes.
    single = {xs[0]: y for xs, y in facts.items() if len(xs) == 1}
    if len(set(single.values())) < 2:
        return None
    seen = {}
    for xs, y in facts.items():
        if len(xs) != 2 or not set(xs) <= single.keys():
            continue
        codes = tuple(single[x] for x in xs)
        if codes in seen and seen[codes][1] != y:
            previous = seen[codes][0]
            needed = set(xs + previous)
            if len({single[x] for x in needed}) == 1:
                needed.add(next(x for x in single if single[x] != codes[0]))
            return [((x,), single[x]) for x in sorted(needed)] + [
                (previous, not y),
                (xs, y),
            ]
        seen[codes] = (xs, y)
    return None


def source_bit(xs, table, indices):
    if any(x in table for x in xs):
        return True
    return any(len({x[i] for x in xs}) > 1 for i in indices)


def propose(history, ask, *, simplify=True):
    facts = {}
    for ticket, flags, late in history:
        xs = relevant(ticket, flags)
        if xs is not None:
            if xs in facts and facts[xs] == late:
                return {"state": "inconclusive", "reason": "conflict"}
            facts[xs] = not late

    def probe(xs):
        answer = ask(*example(*xs))
        if answer is not None:
            facts[xs] = not answer
        return answer is not None

    for x in INPUTS:
        if (x,) not in facts and not probe((x,)):
            return {"state": "inconclusive", "reason": "no-desk"}
    table = tuple(x for x in INPUTS if facts[(x,)])
    if len(table) in (0, len(INPUTS)):
        return {"state": "inconclusive", "reason": "constant-control"}
    inactive = [x for x in INPUTS if x not in table]
    zero = inactive[0]
    pool = [
        (zero, x)
        for x in sorted(
            inactive, key=lambda x: sum(a != b for a, b in zip(zero, x, strict=True))
        )
    ]
    pool.append((zero, table[0]))
    choices = [tuple(i for i, v in enumerate(mask) if v) for mask in INPUTS]

    # A flag constant on all otherwise ineffective items can never change
    # the goal. All other lists already contain an effective item.
    if simplify:
        variable = {i for i in range(5) if len({x[i] for x in inactive}) > 1}
        choices = [opt for opt in choices if set(opt) <= variable]

    def narrow():
        return [
            opt
            for opt in choices
            if all(source_bit(xs, table, opt) == result for xs, result in facts.items())
        ]

    choices = narrow()
    for round_number in range(8):
        if not pool or not choices:
            break

        def merit(pair, candidates=choices):
            votes = sum(source_bit(pair, table, opt) for opt in candidates)
            return (
                min(votes, len(candidates) - votes),
                0 if len(candidates) > 1 else sum(pair[1]),
            )

        chosen = pool[0] if not round_number else max(pool, key=merit)
        pool.remove(chosen)
        if not probe(chosen):
            break
        choices = narrow()
    witness = impossible(facts)
    if len(choices) != 1 or (choices[0] and not witness):
        return {
            "state": "inconclusive",
            "reason": "model-or-evidence",
            "witness": witness,
            "table": table,
        }
    return {
        "state": "petition" if choices[0] else "existing",
        "witness": witness,
        "table": table,
        "change": choices[0],
    }


def decide(ticket, flags, plan, *, permit=False):
    # Data-owner simulation. The downstream decision only receives a bit.
    xs = relevant(ticket, flags)
    if xs is None:
        return False
    if not xs:
        return True
    if "table" not in plan:
        return None
    if len(xs) > 1 and (
        plan["state"] == "inconclusive" or (plan["state"] == "petition" and not permit)
    ):
        return None
    if permit and plan["state"] == "petition":
        bit = source_bit(xs, plan["table"], plan["change"])
        return not bit
    readings = tuple(x in plan["table"] for x in xs)
    return not any(readings)
