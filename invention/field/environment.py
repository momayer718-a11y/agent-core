"""Independent deadline computation and previously unseen policy."""

from itertools import product

from ..charter.study import WORLDS, corpora, referee

EXTRA = "acknowledgement"


def valid(ticket):
    if type(ticket) is not tuple or len(ticket) != 2:
        return False
    now, events = ticket
    if type(now) is not int or now < 0 or type(events) is not tuple:
        return False
    if not all(
        type(event) is tuple
        and len(event) == 2
        and event[0] in ("C", "A", "H", "N")
        and type(event[1]) is int
        and 0 <= event[1] <= now
        for event in events
    ):
        return False
    first = min((t for kind, t in events if kind == "C"), default=None)
    return first is not None and all(t >= first or k == "N" for k, t in events)


def expected(ticket, rule):
    now, events = ticket
    start = min(t for kind, t in events if kind == "C")
    robot, early = (True, False) if rule == EXTRA else rule
    deadline = start + (10 if early else 11)
    for kind, t in events:
        if t < deadline and (
            kind == "H" or (kind == "A" and robot and (rule != EXTRA or t >= start + 2))
        ):
            return False
    return now >= deadline


def new_cases():
    cases = []
    for lag, h, age, again, repeat in product(
        (0, 1, 2, 9, 10, 11),
        (None, 4, 10, 11, 18),
        (9, 10, 11, 24),
        (None, 5),
        (None, 3),
    ):
        events = (("N", 48), ("C", 50), ("A", 50 + lag))
        if h is not None:
            events += (("H", 50 + h),)
        if again is not None:
            events += (("A", 50 + again),)
        if repeat is not None:
            events += (("C", 50 + repeat),)
        now = 50 + age
        cases.append(
            (now, tuple(reversed([event for event in events if event[1] <= now])))
        )
    return tuple(dict.fromkeys(cases))


def setup():
    past, _, held = corpora()
    history = tuple((x, expected(x, WORLDS[0])) for x in past)
    for x, label in history:
        if not all(expected(x, w) == label for w in (*WORLDS, EXTRA)):
            raise AssertionError("inconsistent prior")
    for x in held:
        if not all(expected(x, w) == referee(x, w) for w in WORLDS):
            raise AssertionError("independent verifier disagreement")
    new = new_cases()
    if (
        set(past) & set(held + new)
        or set(held) & set(new)
        or not all(map(valid, past + held + new))
    ):
        raise AssertionError("overlap or malformed")
    return history, held, new
