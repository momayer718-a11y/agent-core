"""Score immutable records after all advice for a batch has been received."""


def require(condition, why):
    if not condition:
        raise AssertionError(why)


def first(flags):
    return next((j for j, flag in enumerate(flags, 1) if flag), None)


def clocks(rows, old, gate):
    loss = first(int(r[5] <= 5) != old[r[0]] for r in rows)
    # Early replacement is tested only on a first-completion connection.
    available = [int(r[3] <= 5) + int(r[4] <= 5) for r in rows]
    one = first(n == 1 for n in available) if gate == 2 else None
    flip = first(i > 0 and available[i - 1] == 2 and x == 1
                 for i, x in enumerate(available)) if gate == 2 else None
    back = first(i > flip and n == 2 for i, n in enumerate(available, 1)) if flip else None
    differences = [(i, 4 * i + min(row[3:5]), 4 * i + max(row[3:5]), row[6])
                   for i, row in enumerate(rows) if row[3] != row[4]]
    if differences:
        changed = differences[0][0] + 1
        tick = min(d[1] for d in differences)
        both = min(d[2] for d in differences)
        usable = min((max(stations, taken) // 4 + 2 for _, _, stations, taken in differences if taken >= 0),
                     default=None)
        if usable is not None and usable > len(rows):
            usable = None
    else:
        changed = tick = both = usable = None
    return [loss, flip, one, back, changed, tick, both, usable]


def lead(rows, decisions, slot, position):
    if position is None:
        return None
    current = position - 1
    q, target = rows[current][0], rows[current][7]
    i = current
    while i >= 0:
        answer = decisions[i][slot + q]
        if answer < 0 or answer % 4 != target:
            break
        i -= 1
    return current - i - 1 if i < current else None


def examine(rows, codes, methods, old, gate):
    clock = clocks(rows, old, gate)
    decisions = [codes[r[9]] for r in rows]
    times, details = [], []
    for j, method in enumerate(methods):
        slot = 7 + 2 * j
        guesses = [d[slot + r[0]] for d, r in zip(decisions, rows)]
        first_guess = first(g >= 0 for g in guesses)
        first_wrong = first(g >= 0 and g % 4 != r[7] for g, r in zip(guesses, rows))
        gaps = [lead(rows, decisions, slot, pos) for pos in clock[:2]]
        times.append([first_guess, first_wrong, *gaps])
        details.append(guesses)
    return clock, times, decisions, details


def point():
    return dict(exact=0, wrong=0, unanswered=0, exact_with_timing=0, extra=0, missing=0,
                held=0, opportunity_numerator=0, lead={}, matrix=[[0] * 5 for _ in range(4)])


def cohort(methods):
    return dict(runs=0, requests=0, timely=0, late=0, T=0, F=0, F_before_T=0, F_after_T=0,
                F_without_T=0, single_ever=0, regained=0, different=0, usable=0,
                no_individual_but_joint=0, both_individual=0, before_T={}, before_F={},
                methods={name: dict(answer=0, exact=0, wrong=0, unanswered=0, extra=0, missing=0,
                                    saved=0, residual=0, false_stops=0, retained=0, ever_answer=0,
                                    ever_wrong=0, T=point(), F=point()) for name in methods})


def count(table, key):
    table[key] = table.get(key, 0) + 1


def signal(pos, d, code):
    if d[4] is None or d[4] >= pos:
        return "no_prior_divergence"
    if d[7] is None or d[7] > pos:
        return "triple_not_yet_available"
    return {0: "conflict", 1: "unique"}.get(code.bit_count(), "ambiguous")


def event_score(stats, guess, target, held, gap, late):
    stats["opportunity_numerator"] += held
    stats["held"] += guess >= 4
    stats["matrix"][target][4 if guess < 0 else guess % 4] += 1
    if guess < 0:
        stats["unanswered"] += 1
        return
    chosen = guess % 4
    if chosen == target:
        stats["exact"] += 1
        stats["exact_with_timing"] += (guess >= 4) == late
        require(gap is not None, "missing lead")
        count(stats["lead"], str(gap))
    else:
        stats["wrong"] += 1
        stats["extra"] += bool(chosen & ~target)
        stats["missing"] += bool(target & ~chosen)


def update(c, rows, clock, decisions, details, times):
    t, f, one, back, d, _, _, usable = clock
    c["runs"] += 1
    c["requests"] += len(rows)
    c["T"] += t is not None
    c["F"] += f is not None
    c["F_before_T"] += f is not None and t is not None and f < t
    c["F_after_T"] += f is not None and t is not None and f > t
    c["F_without_T"] += f is not None and t is None
    c["single_ever"] += one is not None
    c["regained"] += back is not None
    c["different"] += d is not None
    c["usable"] += usable is not None
    for event, pos in zip(("T", "F"), (t, f)):
        if pos:
            count(c["before_" + event], signal(pos, clock, decisions[pos - 1][0]))
    for row in rows:
        c["timely" if row[5] <= 5 else "late"] += 1
        c["no_individual_but_joint"] += row[7] == 0 and row[8] == 1
        c["both_individual"] += row[7] == 3
    for stats, guesses, timing in zip(c["methods"].values(), details, times, strict=True):
        stats["ever_answer"] += timing[0] is not None
        stats["ever_wrong"] += timing[1] is not None
        held = sum(g >= 4 for g in guesses)
        for row, g in zip(rows, guesses, strict=True):
            if row[5] > 5:
                stats["saved" if g >= 4 else "residual"] += 1
            else:
                stats["false_stops" if g >= 4 else "retained"] += 1
            if g < 0:
                stats["unanswered"] += 1
            else:
                stats["answer"] += 1
                target = row[7]
                choice = g % 4
                stats["exact" if choice == target else "wrong"] += 1
                stats["extra"] += bool(choice & ~target)
                stats["missing"] += bool(target & ~choice)
        for key, pos, gap in zip(("T", "F"), (t, f), timing[2:]):
            if pos:
                row = rows[pos - 1]
                event_score(stats[key], guesses[pos - 1], row[7], held, gap, row[5] > 5)


def validate(c):
    require(c["requests"] == c["timely"] + c["late"], "opportunities")
    require(c["F"] == c["F_before_T"] + c["F_after_T"] + c["F_without_T"], "transitions")
    for stats in c["methods"].values():
        require(stats["answer"] + stats["unanswered"] == c["requests"], "advice")
        require(stats["answer"] == stats["exact"] + stats["wrong"], "attribution")
        require(stats["saved"] + stats["residual"] == c["late"], "late")
        require(stats["false_stops"] + stats["retained"] == c["timely"], "timely")
        for key in ("T", "F"):
            p = stats[key]
            require(c[key] == p["exact"] + p["wrong"] + p["unanswered"], key)
            require(sum(p["lead"].values()) == p["exact"], "lead times")
            require(sum(map(sum, p["matrix"])) == c[key] == sum(c["before_" + key].values()), "table")
