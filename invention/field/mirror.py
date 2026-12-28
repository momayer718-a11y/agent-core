"""A small factorial experiment for the ten-minute response requirement."""

from itertools import product

# Delays in the interval (0, 10) and (10, infinity) use representatives.
EARLY, DUE, LATE, ABSENT = 4, 10, 13, None
# An absent human and a late human are separate: e.g. some desks might
# accept a bot only when no human has intervened, or only if one follows.
_ORDER = (
    (LATE, ABSENT, EARLY),
    (LATE, DUE, ABSENT),
    (DUE, ABSENT, ABSENT),
    (LATE, ABSENT, DUE),
    (LATE, LATE, EARLY),
    (DUE, DUE, ABSENT),
    (DUE, ABSENT, EARLY),
    (DUE, ABSENT, DUE),
    (LATE, LATE, DUE),
    (LATE, DUE, EARLY),
    (LATE, DUE, DUE),
    (DUE, DUE, EARLY),
    (DUE, DUE, DUE),
    (LATE, DUE, LATE),
    (LATE, ABSENT, ABSENT),
    (LATE, LATE, ABSENT),
    (LATE, ABSENT, LATE),
    (LATE, LATE, LATE),
)


def _bucket(delay):
    if delay is None:
        return ABSENT
    if delay < DUE:
        return EARLY
    return DUE if delay == DUE else LATE


def _cell(ticket, keep_h, keep_a):
    now, events = ticket
    start = min(t for k, t in events if k == "C")

    def first(kind, keep):
        return min(
            (t - start for k, t in events if k == kind and (keep or t > start)),
            default=None,
        )

    return (
        _bucket(now - start),
        _bucket(first("H", keep_h)),
        _bucket(first("A", keep_a)),
    )


def _ticket(cell, base):
    age, h, *bots = cell
    events = [("C", base)]
    if h is not None:
        events.append(("H", base + h))
    events.extend(("A", base + a) for a in bots if a is not None)
    return base + (19 if age == LATE else DUE), tuple(events)


def _unique(labels):
    return next(iter(labels)) if len(labels) == 1 else None


def learn(history, desk):
    # Before ten minutes, or with a timely human, there is no violation.
    # Do not impose a common edge convention for pending and closed tickets.
    observations = {}
    ties = []
    for ticket, label in history:
        key = _cell(ticket, True, True)
        if key != _cell(ticket, False, False):
            ties.append((ticket, label))
        elif label is not None:
            observations.setdefault(key, set()).add(label)

    left = 16
    attempts = {}
    resolved = set(observations)

    def ask(key):
        nonlocal left
        probe = _ticket(key, 5 + left)
        left -= 1
        attempts[key] = attempts.get(key, 0) + 1
        reply = desk(probe)
        if reply is not None:
            resolved.add(key)
            if 0 in key:
                ties.append((probe, reply))
            else:
                observations.setdefault(key, set()).add(reply)

    def lookup(key):
        if key in observations:
            return _unique(observations[key])
        age, human, _ = key
        if age == EARLY or human == EARLY:
            return False
        return None

    # Probe each channel at delay zero. For bots wait for a known contrast
    # between an early bot and the outcome after discarding that bot.
    # The next bot, if present, may matter even if absence does not.
    # An unanswered question goes behind several fresh ones, then retries.
    bot_test = None
    while left:
        if bot_test is None:
            for age, h, a in _ORDER:
                if a == EARLY:
                    x = lookup((age, h, a))
                    for later in (ABSENT, DUE, LATE):
                        y = lookup((age, h, later))
                        if x is not None and y is not None and x != y:
                            bot_test = (age, h, 0, later)
                            break
                    if bot_test is not None:
                        break
        order = list(_ORDER)
        order.insert(4, (LATE, 0, ABSENT))
        if bot_test is not None:
            order.insert(6, bot_test)
        pending = [
            (i + 5 * attempts.get(key, 0), i, key)
            for i, key in enumerate(order)
            if key not in resolved and attempts.get(key, 0) < 2
        ]
        if not pending:
            break
        ask(min(pending)[2])

    choices = []
    for keep in product((False, True), repeat=2):
        if all(
            lookup(_cell(ticket, *keep)) in (None, label)
            for ticket, label in ties
            if label is not None
        ):
            choices.append(keep)

    def predict(ticket):
        # A conflict specific to ties should not erase disjoint evidence.
        keys = {
            _cell(ticket, *keep) for keep in (choices or ((False, False), (True, True)))
        }
        if not choices and len(keys) > 1:
            return None
        return _unique({lookup(key) for key in keys})

    return predict
