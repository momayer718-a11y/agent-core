"""Synthesize first-response predicates, then request decisions on disagreements."""

import json
from collections import Counter
from itertools import combinations, product

GOAL = "从工单流水标出违反 10 分钟首响要求的工单"
LIMIT = 10
KINDS = "ACHN"  # Auto, Customer, Human, internal Note
WORLDS = tuple(product((False, True), repeat=2))


def tickets(starts, human, auto, extras):
    """Generate unordered event bags. First contact, lags in minutes, snapshot."""
    for (start, now), h, a, (repeat, note) in product(starts, human, auto, extras):
        events = [("C", start)]
        for kind, lag in [("H", h), ("A", a), ("C", repeat), ("N", note)]:
            if lag is not None and start + lag <= now:
                events.append((kind, start + lag))
        yield (now, tuple(reversed(events)))


def corpora():
    extras = [(None, None), (3, -1), (5, 2), (1, 12)]
    past = tickets([(1, 30), (23, 30)], [None, 3, 11, 16], [None, 18], extras)
    probes = tickets([(4, 27)], [None, 3, 10, 14], [None, 2, 10, 12], extras)
    unseen = tickets(
        [(7, 40), (20, 31), (34, 44), (43, 52)],
        [None, 1, 7, 9, 10, 11, 13],
        [None, 1, 9, 10, 11, 15],
        [(None, None), (4, -2), (6, 1), (8, 11)],
    )
    # Some future tickets have a second human response, unseen in archives.
    repeated = [
        (now, (("H", now),) + events)
        for now, events in tickets(
            [(9, 28)], [2, 4, 9], [None, 7], [(None, None), (3, -2)]
        )
    ]
    return tuple(
        tuple(dict.fromkeys(group)) for group in (past, probes, [*unseen, *repeated])
    )


def mutate(pool):
    """Move one timestamp by one minute, or repeat one event at snapshot."""
    generated = {}
    for now, events in pool:
        for i, (kind, t) in enumerate(events):
            edits = [events[:i] + ((kind, t + d),) + events[i + 1 :] for d in (-1, 1)]
            edits.append(((kind, now),) + events)
            for edit in edits:
                start = min(t for k, t in edit if k == "C")
                if all(0 <= t <= now and (k == "N" or start <= t) for k, t in edit):
                    generated[now, tuple(sorted(edit))] = None
    return tuple(generated)


def referee(ticket, world):
    """Independent reference semantics by minute-by-minute clock simulation."""
    auto_ok, equality_late = world
    now, events = ticket
    elapsed = None
    for minute in range(now + 1):
        if elapsed is None:
            if ("C", minute) not in events:
                continue
            elapsed = 0
        if equality_late and elapsed == LIMIT:
            return True
        if ("H", minute) in events or (auto_ok and ("A", minute) in events):
            return False
        if elapsed == LIMIT and minute < now:
            return True
        elapsed += 1
    return False


def endpoints():
    for size in range(1, len(KINDS) + 1):
        for chars in combinations(KINDS, size):
            for op in ("min", "max"):
                yield op, "".join(chars)


def synthesize():
    return tuple(product(endpoints(), endpoints(), (">", ">=")))


def predict(program, ticket):
    left, right, op = program
    now, events = ticket

    def value(expr):
        agg, kinds = expr
        fn = min if agg == "min" else max
        return fn((t for k, t in events if k in kinds), default=now)

    delta = value(right) - value(left)
    return delta > LIMIT if op == ">" else delta >= LIMIT


def constrain(programs, examples):
    for ticket, label in examples:
        programs = tuple(p for p in programs if predict(p, ticket) == label)
    return programs


def choose(programs, pool):
    # Do not let redundant syntax multiply votes. Never discard aliases on test.
    signatures = {tuple(predict(p, x) for x in pool) for p in programs}
    if len(signatures) < 2:
        return None
    counts = [sum(column) for column in zip(*signatures)]
    i = max(
        range(len(pool)),
        key=lambda i: (
            min(counts[i], len(signatures) - counts[i]),
            -len(pool[i][1]),
            -i,
        ),
    )
    return pool[i]


def decide(programs, ticket):
    if not programs:
        return "conflict"
    first = predict(programs[0], ticket)
    for p in programs[1:]:
        if predict(p, ticket) != first:
            return "unknown"
    return first


def resolve(programs, pool, answer, budget=2):
    queries = []
    for _ in range(budget):
        x = choose(programs, pool)
        if x is None:
            break
        queries.append((x, answer(x)))
        programs = constrain(programs, queries[-1:])
    return programs, queries


def score(programs, test, labels):
    pred = [decide(programs, x) for x in test]
    return {
        "wrong": sum(
            type(v) is bool and v != y for v, y in zip(pred, labels, strict=True)
        ),
        "unknown": pred.count("unknown"),
        "conflict": pred.count("conflict"),
    }


def random_pair_control(programs, pool, answer, test, labels):
    # Integrate over every unordered pair without replacement, caching identical fits.
    fits = Counter(
        constrain(programs, ((x, answer(x)) for x in pair))
        for pair in combinations(pool, 2)
    )
    unknown = wrong = exact = 0
    for fit, n in fits.items():
        s = score(fit, test, labels)
        exact += n * (sum(s.values()) == 0)
        unknown += n * s["unknown"]
        wrong += n * s["wrong"]
    return {
        "pairs": fits.total(),
        "perfect_pairs": exact,
        "total_unknown": unknown,
        "total_wrong": wrong,
    }


def hidden_content(programs):
    # Another organization counts substantive auto answers, but exports no text.
    visible = (29, (("A", 5), ("C", 2)))
    answers = [
        (visible, referee(visible, (substantive, False)))
        for substantive in (False, True)
    ]
    revised = constrain(programs, answers)
    return {
        "ticket": visible,
        "labels": [y for _, y in answers],
        "before": score(programs, *zip(*answers)),
        "after": decide(revised, visible),
    }


def run():
    past, pool, test = corpora()
    base = synthesize()
    history = [(x, referee(x, WORLDS[0])) for x in past]
    assert all(referee(x, w) == y for x, y in history for w in WORLDS)
    fit = constrain(base, history)
    signatures = {tuple(predict(p, x) for x in pool) for p in fit}
    labels = [tuple(referee(x, w) for x in test) for w in WORLDS]
    splits = [sum(row) for row in zip(*labels)]
    report = {
        "goal": GOAL,
        "past": len(past),
        "probes": len(pool),
        "test": len(test),
        "programs": len(base),
        "consistent": len(fit),
        "probe_signatures": len(signatures),
        "unresolved_world_disagreements": sum(0 < n < len(WORLDS) for n in splits),
        "forced_total_error_floor": sum(min(n, len(WORLDS) - n) for n in splits),
        "worlds": [],
    }
    edits = mutate(pool)
    report["mutated_probes"] = len(edits)
    for w, truth in zip(WORLDS, labels):

        def ask(x, w=w):
            return referee(x, w)

        cold, start_questions = resolve(base, pool, ask, len(base))
        cold, followup = resolve(cold, edits, ask, len(cold))
        solved, queries = resolve(fit, pool, ask)
        fixed, extra = resolve(solved, pool, ask, len(solved))
        expanded, invented = resolve(fixed, edits, ask, len(fixed))
        if w == (False, False):
            report["hidden_content"] = hidden_content(expanded)
        report["worlds"].append(
            {
                "auto_counts": w[0],
                "equality_late": w[1],
                "goal_only": score(base, test, truth),
                "first_fit": score(fit[:1], test, truth),
                "cold_active": score(cold, test, truth),
                "cold_questions": len(start_questions) + len(followup),
                "history_only": score(fit, test, truth),
                "one_answer": score(constrain(fit, queries[:1]), test, truth),
                "random_two": random_pair_control(fit, pool, ask, test, truth),
                "queries": queries,
                "active": score(solved, test, truth),
                "fixed_extra": extra,
                "fixed_exhausted": score(fixed, test, truth),
                "invented": invented,
                "expanded": score(expanded, test, truth),
                "remaining": len(expanded),
                "example_program": expanded[0] if expanded else None,
            }
        )
    return report


if __name__ == "__main__":
    print(json.dumps(run(), ensure_ascii=False, sort_keys=True, indent=2))
