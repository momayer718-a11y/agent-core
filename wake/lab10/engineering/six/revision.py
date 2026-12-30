"""Require an earlier slow reading that survived at least this much separation."""


def estimate(history, *, accept_transition=True, proxy=False):
    if len(history) < 2:
        return 1, 1
    origin = history[0][0]
    period = origin - history[1][0]
    values = [1, 1]
    span = -1
    for j, (earlier, later) in enumerate(zip(history, history[1:])):
        age, w, sent, _, _ = earlier
        age2, w2, sent2, done2, _ = later
        if done2 is None or sent is None:
            continue
        s = origin - age + (w if proxy else sent)
        s2 = origin - age2 + (w2 if proxy else sent2)
        offset, gap = s - j * period, s2 - s
        reading = done2 - sent2
        if offset == 0 and reading > 2 and (accept_transition or w == w2):
            span = max(span, gap)
        if w != w2 or offset not in (0, 1):
            continue
        if offset == 0 and reading <= 2 and values[0] > 2 and gap > span:
            continue
        values[offset] = reading
    return tuple(values)


def decide(history):
    a, b = estimate(history)
    return int(a > b + 1)


def no_transition(history):
    a, b = estimate(history, accept_transition=False)
    return int(a > b + 1)


def no_preparation(history):
    a, b = estimate(history, proxy=True)
    return int(a > b + 1)
