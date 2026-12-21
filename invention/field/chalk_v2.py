"""Active learning for a ten-minute first-response policy (pure in-memory)."""

from itertools import product


def _features(ticket):
    now, events = ticket
    start = min(t for kind, t in events if kind == "C")
    human = min((t - start for kind, t in events if kind == "H"), default=None)
    bots = tuple(sorted(t - start for kind, t in events if kind == "A"))
    follow = max(t - start for kind, t in events if kind == "C")
    return now - start, human, bots, follow


def _hypotheses():
    # Human and pending tickets can use different deadline conventions.
    for human, pending in product((9, 10), repeat=2):
        yield human, pending, "ignore", 0, 0, 0
        # An acknowledgement may be too early to be considered a reply.
        for low in range(11):
            for high in range(max(low, 9), 11):
                for mode in ("first", "any") if low else ("first",):
                    yield human, pending, mode, low, high, 0
                    if high == 9 and pending == 10:
                        yield human, pending, mode, low, high, 1
        for high in range(9):
            yield human, pending, "first", 0, high, 0
        for high in (9, 10):
            for mode in ("paired", "unpaired", "follow", "double"):
                yield human, pending, mode, 0, high, 0
            # A bot may start a second clock or grant a fixed extension.
            for mode in ("restart", "last", "needs_h", "fixed"):
                for limit in range(1, 12):
                    yield human, pending, mode, 0, high, limit
            # Separate expiry for an unanswered second clock.
            for limit in (9, 10):
                yield human, pending, "separate", 0, high, limit


def _vote(features, rule):
    age, h, bots, follow = features
    human, pending, mode, low, high, limit = rule
    if h is not None and h <= human:
        return False
    basic = h is not None or age > pending
    if not bots or mode == "ignore":
        return basic
    a = bots[0]
    if mode == "any":
        a = next((v for v in bots if v >= low), 11)
    if a < low or a > high:
        # The robot might count as a completed but late reply at minute ten.
        return basic or (limit == 1 and mode in ("any", "first") and a == 10)
    if mode in ("first", "any"):
        return False
    if mode == "paired":
        return basic and h is None
    if mode == "unpaired":
        return basic and h is not None
    if mode == "follow":
        return basic and follow > a
    if mode == "double":
        return basic and (len(bots) < 2 or bots[1] > high)
    if mode == "needs_h" and h is None:
        return basic
    if mode == "last":
        a = max(v for v in bots if v <= high)
    if mode == "fixed":
        a = 10
    if mode == "separate" and h is None:
        limit = pending
    return basic and (age if h is None else h) > a + limit


def _case(age, h=None, *bots, follow=0):
    origin = 37
    events = (("C", origin),)
    if h is not None:
        events = (("H", origin + h),) + events
    if follow:
        events += (("C", origin + follow),)
    events += tuple(("A", origin + a) for a in reversed(bots))
    return origin + age, events


def _pool():
    # Start with independent controls, including the previously conflated
    # observations. Never assume the labels of another installation.
    yield _case(23, None, 4)
    yield _case(23, 10)
    yield _case(10)
    yield _case(11, 11, 1)
    yield _case(23, 13, 4)
    # Matched checks, used first if the surviving explanations agree.
    yield _case(23, 11, 1)
    yield _case(23, 11, 4)
    yield _case(23, 14, 4)
    yield _case(23, None, 1)
    yield _case(23, None, 10)
    yield _case(10, None, 10)
    yield _case(10, 10)
    yield _case(23, 11, 0, 4, follow=8)
    yield _case(23, 11, 4, follow=8)
    yield _case(23, 0, 1, follow=8)
    yield _case(23, 11, 9)
    yield _case(10, None, 0, 9)
    for a in range(11):
        yield _case(23, None, a)
        yield _case(11, 11, a)
        yield _case(23, 22, a)
        yield _case(23, 11, 0, a)
        yield _case(23, None, 0, a)
    for h in range(10, 23):
        for a in (1, 4, 9, 10):
            yield _case(23, h, a)
            yield _case(h, None, a)
            yield _case(23, h, 0, a)


def learn(history, desk):
    rules = list(_hypotheses())
    known = {}

    def record(x, label):
        if label is not None:
            known.setdefault(x, set()).add(label)
            rules[:] = [r for r in rules if _vote(x, r) == label]

    for ticket, answer in history:
        record(_features(ticket), answer)
    candidates = {ticket: _features(ticket) for ticket in _pool()}
    split_cache = {}
    for i in range(16):
        chosen = next(iter(candidates))
        if i >= 5 and len(rules) > 1:
            # Maximise the smaller side of the split. Ties follow pool order.
            best = 0
            for ticket, x in candidates.items():
                if x not in split_cache:
                    yes = sum(_vote(x, r) for r in rules)
                    split_cache[x] = min(yes, len(rules) - yes)
                split = split_cache[x]
                if split > best:
                    best = split
                    chosen = ticket
                    if best == len(rules) // 2:
                        break
        size = len(rules)
        record(candidates.pop(chosen), desk(chosen))
        if len(rules) != size:
            split_cache.clear()

    def predict(ticket):
        x = _features(ticket)
        if x in known:
            answers = known[x]
            return next(iter(answers)) if len(answers) == 1 else None
        if not rules:
            return None
        answer = _vote(x, rules[0])
        for rule in rules[1:]:
            if _vote(x, rule) != answer:
                return None
        return answer

    return predict
