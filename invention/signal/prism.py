"""First-response inference over a finite family of clocks and bot policies."""

from itertools import product

_PATTERNS = tuple(product((False, True), repeat=5))
_BIT = {p: 1 << i for i, p in enumerate(_PATTERNS)}
_ALL = (1 << len(_PATTERNS)) - 1


def _selector(bits, level=0):
    """Shannon expansion, using truth vectors to avoid confusing True and 1."""
    if all(bits):
        return True
    if not any(bits):
        return False
    half = len(bits) // 2
    left, right = bits[:half], bits[half:]
    if left == right:
        return _selector(left, level + 1)
    lo = _selector(left, level + 1)
    hi = _selector(right, level + 1)
    neg = ("not", level)
    if lo is False:
        return level if hi is True else ("and", level, hi)
    if hi is False:
        return neg if lo is True else ("and", neg, lo)
    if lo is True:
        return ("or", neg, hi)
    if hi is True:
        return ("or", level, lo)
    return ("or", ("and", neg, lo), ("and", level, hi))


def _window(ticket, rule):
    """False or True is a forced label. Otherwise return candidate A indices."""
    now, events = ticket
    expires, h_min, h_max, a_min, a_max, which = rule
    start = min(t for k, t in events if k == "C")
    if now - start < expires:
        return False
    bots = []
    for i, (k, t) in enumerate(events):
        delay = t - start
        if k == "H" and h_min <= delay <= h_max:
            return False
        if k == "A" and a_min <= delay <= a_max:
            bots.append((t, i))
    if not bots:
        return True
    if which == "any":
        return tuple(i for t, i in bots)
    limit = (min if which == "first" else max)(t for t, i in bots)
    return tuple(i for t, i in bots if t == limit)


class _Candidate:
    """Conjunction of negative literals and positive disjunctions."""

    def __init__(self, rule):
        self.rule = rule
        self.no = 0
        self.yes = 0
        self.clauses = []

    def update(self, ticket, flags, violation):
        indices = _window(ticket, self.rule)
        if type(indices) is bool:
            return indices == violation
        mask = 0
        for i in indices:
            mask |= _BIT[flags[i]]
        if violation:
            self.no |= mask
        else:
            self.clauses.append(mask)
        for clause in self.clauses:
            remaining = clause & ~self.no
            if not remaining:
                return False
            if remaining.bit_count() == 1:
                self.yes |= remaining
        return True


def _common(models):
    yes = no = _ALL
    for model in models:
        yes &= model.yes
        no &= model.no
    return yes, no


def _controls(yes, no):
    # Vary delay, order, secondary customer messages and notes.
    c = ("C", 0)
    a = ("A", 0)
    for t in (0, 10):
        yield (17, (("H", t), c)), (None, None)
    yield (10, (c,)), (None,)
    if yes:
        good = next(p for p in _PATTERNS if _BIT[p] & yes)
        for t in (0, 10):
            yield (17, (("A", t), c)), (good, None)
        if no:
            bad = next(p for p in _PATTERNS if _BIT[p] & no)
            for early, late in ((bad, good), (good, bad)):
                yield (17, (("A", 5), c, ("A", 1))), (late, None, early)
            yield (
                (17, (("N", 3), ("C", 9), c, ("A", 11), a)),
                (None, None, None, good, bad),
            )


def learn(history, ask):
    models = [
        _Candidate(r)
        for r in product(
            (11, 10), (0, 1), (10, 9), (0, 1), (10, 9), ("any", "first", "last")
        )
    ]

    def incorporate(ticket, flags, label):
        models[:] = [m for m in models if m.update(ticket, flags, label)]

    for row in history:
        incorporate(*row)

    # Minute 1, observed at minute 17, is inside all candidate windows.
    # A singleton identifies one cell irrespective of the other 31 cells.
    calls = 0
    online = True
    for p in _PATTERNS:
        if not models or calls >= 24:
            break
        yes, no = _common(models)
        if (yes | no) & _BIT[p]:
            continue
        ticket = (17, (("C", 0), ("A", 1)))
        flags = (None, p)
        label = ask(ticket, flags)
        calls += 1
        if label is None:
            online = False
            break
        incorporate(ticket, flags, label)

    if online and models:
        for ticket, flags in _controls(*_common(models)):
            if not models or calls >= 24:
                break
            label = ask(ticket, flags)
            calls += 1
            if label is None:
                break
            incorporate(ticket, flags, label)

    if not models:
        return None, lambda ticket, readings: None

    yes, no = _common(models)
    # One bit cannot mark yes, no and unobserved simultaneously. Certify
    # the larger known side and keep the mixed bucket explicitly uncertain.
    on = yes if yes.bit_count() >= no.bit_count() else _ALL ^ no
    selector = _selector(tuple(bool(on & _BIT[p]) for p in _PATTERNS))

    def response(bucket):
        if bucket & ~yes == 0:
            return True
        if bucket & ~no == 0:
            return False
        return None

    meaning = {True: response(on), False: response(_ALL ^ on), None: response(_ALL)}
    rules = tuple(m.rule for m in models)

    def predict(ticket, readings):
        possible = set()
        for rule in rules:
            verdict = _window(ticket, rule)
            if type(verdict) is not bool:
                replies = {meaning[readings[i]] for i in verdict}
                if True in replies:
                    verdict = False
                elif None in replies:
                    return None
                else:
                    verdict = True
            possible.add(verdict)
            if len(possible) > 1:
                return None
        return next(iter(possible))

    return selector, predict
