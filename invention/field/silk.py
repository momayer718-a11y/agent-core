"""Learn a first-response deadline table.  No state is shared across desks."""

from itertools import product

_LIMIT = 10
# (snapshot after deadline, no H by deadline, A early / at / missing)
_CELLS = tuple(product((0, 1), (0, 1), (0, 1, 2)))
_CONTROLS = (
    (1, 1, 0),  # only an early bot reply
    (1, 0, 2),  # human exactly at deadline
    (0, 1, 2),  # no response, snapshot exactly at deadline
    (1, 1, 1),  # bot exactly at deadline
)


def _cell(ticket, skip_ties=()):
    now, events = ticket
    start = min(t for k, t in events if k == 'C')
    end = start + _LIMIT
    if now < end:
        return None
    bot = 2
    no_human = 1
    for kind, t in events:
        if t > end or (t == start and kind in skip_ties):
            continue
        if kind == 'H':
            if t < end:
                return None
            no_human = 0
        if kind == 'A':
            bot = min(bot, int(t == end))
    return (int(now > end), no_human, bot)


def _example(cell, start):
    after, no_human, bot = cell
    events = [('C', start)]
    if not no_human:
        events.append(('H', start + _LIMIT))
    if bot != 2:
        events.append(('A', start + (4 if bot == 0 else _LIMIT)))
    return start + _LIMIT + 5 * after, tuple(events)


def _leq(a, b):
    return all(x <= y for x, y in zip(a, b))


def _infer(cell, observed):
    """Earlier responses and a shorter wait cannot aggravate a violation."""
    if cell in observed:
        labels = observed[cell]
        return next(iter(labels)) if len(labels) == 1 else None
    violation = any(True in ys and _leq(x, cell) for x, ys in observed.items())
    compliant = any(False in ys and _leq(cell, x) for x, ys in observed.items())
    return None if violation == compliant else violation


def learn(history, desk):
    observed = {}
    for ticket, label in history:
        cell = _cell(ticket)
        if cell is not None:
            observed.setdefault(cell, set()).add(label)

    # Ask about isolated choices first, then interactions still unresolved.
    # At most 12 distinct cells, including any temporarily unavailable ones.
    order = _CONTROLS + tuple(x for x in _CELLS if x not in _CONTROLS)
    answered = False
    for i, cell in enumerate(order):
        if _infer(cell, observed) is not None:
            continue
        answer = desk(_example(cell, 13 + i))
        if answer is not None:
            answered = True
            observed.setdefault(cell, set()).add(answer)

    table = {x: _infer(x, observed) for x in _CELLS}

    # Unordered events leave the meaning of a same-minute response unclear.
    # Test each channel where changing its eligibility changes the result.
    # A bot may matter only in conjunction with a human at the deadline.
    skip_ties = set()
    if answered:
        if desk((39, (('C', 21), ('H', 21)))) is True:
            skip_ties.add('H')
        for after, no_human in ((1, 1), (0, 1), (1, 0), (0, 0)):
            if (table[after, no_human, 0] is False
                    and table[after, no_human, 2] is True):
                now, events = _example((after, no_human, 2), 21)
                if desk((now, events + (('A', 21),))) is True:
                    skip_ties.add('A')
                break

    def predict(ticket):
        cell = _cell(ticket, skip_ties)
        return False if cell is None else table[cell]

    return predict
