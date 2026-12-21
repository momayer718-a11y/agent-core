"""Follow-up holdout fixed after first scores, before reading revisions."""

from itertools import product

from .environment import expected, setup, valid, EXTRA

RULES = tuple(product((*range(12), "second"), (False, True)))


def family(rule):
    minimum, early = rule
    if minimum == "second":
        return "count"
    if minimum in (0, 11):
        return "ordinary"
    if minimum == 2 and not early:
        return "exposed"
    return "thresholds"


def adjudicate(x, rule):
    now, events = x
    start = min(t for k, t in events if k == "C")
    minimum, early = rule
    limit = 9 if early else 10
    if now - start <= limit:
        return False
    if any(k == "H" and t - start <= limit for k, t in events):
        return False
    lags = [t - start for k, t in events if k == "A" and t - start <= limit]
    return len(lags) < 2 if minimum == "second" else all(t < minimum for t in lags)


def corpus():
    history, held, more = setup()
    rows = {}
    for age, auto, human, again, extra in product(
        (9, 10, 11, 25),
        (None, *range(12)),
        (None, 4, 10, 11),
        (None, 5, 9),
        (False, True),
    ):
        times = (
            ("C", 0),
            ("A", auto),
            ("H", human),
            ("A", again),
            ("C", 3 if extra else None),
            ("N", -2 if extra else None),
        )
        x = (
            143 + age,
            tuple(
                (k, t + 143) for k, t in reversed(times) if t is not None and t <= age
            ),
        )
        rows[x] = None
    fresh = tuple(rows)
    if set(fresh) & (set(dict(history)) | set(held + more)) or not all(
        map(valid, fresh)
    ):
        raise AssertionError("holdout error")
    for rule in RULES:
        if any(adjudicate(x, rule) != y for x, y in history):
            raise AssertionError("inconsistent history")
        if family(rule) in ("ordinary", "exposed"):
            old = EXTRA if family(rule) == "exposed" else (rule[0] == 0, rule[1])
            if any(
                adjudicate(x, rule) != expected(x, old) for x in held + more + fresh
            ):
                raise AssertionError("adjudicators disagree")
    return history, held + more, fresh
