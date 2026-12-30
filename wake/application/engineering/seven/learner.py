"""Only local pipe flags and completed records enter a choice.

A past row contains the three flags as a bit word, time voluntarily held,
time from wake-up to the first offer, and time from that offer to completion.
Port identities are preserved. There is no role map or batch label.
"""


def habit(past):
    return int(bool(past) and past[0][3] > 1)


def decide(past, inferred):
    """Prefer the shortest hold whose predicted offer has always run at the best speed."""
    old = habit(past)
    if not old or inferred is None:
        return old
    times = [row[3] for row in past]
    at = [service for _, _, offer, service in past if offer == inferred]
    if at and max(at) == min(times) and min(times) < max(times):
        return 0
    return old


def exact(past, current):
    observed = {offer-held for flags, held, offer, _ in past if flags == current}
    return decide(past, next(iter(observed)) if len(observed) == 1 else None)


def view(history, method):
    past = list(history)
    if len(past) > 4:
        if method == "erase":
            del past[4]
        elif method == "cross":
            a, b = past[3], past[4]
            past[3], past[4] = (b[0], *a[1:]), (a[0], *b[1:])
    return tuple(past)


def choose(past, current, rule, method):
    if method == "bare":
        return 0
    if method == "paid":
        return 1
    if method == "keep":
        return habit(past)
    if method == "any":
        return habit(past) if current == 7 else 0
    if method == "sticky" and any(x[1] == 0 for x in past[1:]):
        return 0
    return rule(past, current)
