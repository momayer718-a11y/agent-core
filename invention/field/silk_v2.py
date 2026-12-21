"""Active learner for a ten-minute first-response SLA."""

# Separate late human replies from missing ones.  The latter's rules need
# not apply once a ticket has received a human reply.
_ROWS = {
    "open": (11, None),
    "late": (11, 11),
    "pending": (10, None),
    "resolved": (11, 10),
    "simultaneous": (10, 10),
}
_PARENT = {"pending": "open", "resolved": "late", "simultaneous": "late"}
_PRIMARY = ("open", "late")

# Acknowledgements may be disregarded early or expire before the deadline.
# The empty set represents a channel that never satisfies the SLA.
_WINDOWS = (frozenset(),) + tuple(
    frozenset(range(lo, hi + 1)) for lo in range(11) for hi in range(lo, 11)
)


def _describe(ticket, count_zero=True):
    now, events = ticket
    c = min(t for k, t in events if k == "C")
    h = min(
        (t - c for k, t in events if k == "H" and (count_zero or t > c)), default=None
    )
    if now - c < 10 or (h is not None and h < 10):
        return None, ()
    bots = tuple(sorted(t - c for k, t in events if k == "A" and t <= c + 10))
    if h is None:
        return ("pending" if now - c == 10 else "open"), bots
    if h == 10:
        return ("simultaneous" if now - c == 10 else "resolved"), bots
    return "late", bots


def _example(row, delays):
    age, human = _ROWS[row]
    events = [("C", 17)]
    if human is not None:
        events.append(("H", 17 + human))
    events.extend(("A", 17 + d) for d in delays)
    return 17 + age, tuple(events)


def _unique(values):
    labels = set(values)
    return next(iter(labels)) if len(labels) == 1 else None


def learn(history, desk):
    facts = {row: {} for row in _ROWS}
    attempted = set()
    left = 16

    def record(row, delays, answer):
        if answer is not None:
            facts[row].setdefault(delays, set()).add(answer)

    for ticket, answer in history:
        row, delays = _describe(ticket)
        if row:
            record(row, delays, answer)

    def ask(row, *delays):
        nonlocal left
        key = (row, delays)
        if not left or key in attempted or delays in facts[row]:
            return
        attempted.add(key)
        left -= 1
        record(row, delays, desk(_example(row, delays)))

    def base(row):
        return _unique(facts[row].get((), ()))

    def windows(row):
        return tuple(
            w
            for w in _WINDOWS
            if all(
                labels == {w.isdisjoint(ds)} for ds, labels in facts[row].items() if ds
            )
        )

    # Cross early/late bot times with missing/late human. No cross-site label.
    for row in _PRIMARY:
        ask(row, 1)
    for row in _ROWS:
        ask(row)
    for row in _PRIMARY:
        ask(row, 9)
    left -= 1
    same_minute = desk((32, (("C", 17), ("H", 17))))
    count_zero = (True, False) if same_minute is None else (not same_minute,)

    # Resolve both ends of an accepted interval. If neither endpoint works,
    # test the interior before assuming there is no eligible bot response.
    for row in _PRIMARY:
        if facts[row].get((1,)) == {False}:
            ask(row, 0)
        if facts[row].get((9,)) == {False}:
            ask(row, 10)
        if facts[row].get((1,)) == facts[row].get((9,)) == {True}:
            ask(row, 4)

    def plausible(row):
        candidates = windows(row)
        # Use ordinary early or late cutoffs; retain arbitrary interior
        # intervals if the data refute both. No answer => no narrowing.
        anchored = tuple(w for w in candidates if not w or 1 in w or 9 in w)
        return anchored or candidates

    # Resolve remaining primary cutoffs by bisecting the version space.
    while left:
        choices = []
        for row in _PRIMARY:
            ws = plausible(row)
            for d in range(11):
                if (row, (d,)) in attempted or (d,) in facts[row]:
                    continue
                yes = sum(d in w for w in ws)
                gain = min(yes, len(ws) - yes)
                if gain:
                    choices.append((gain, -abs(d - 4), row, d))
        if not choices:
            break
        _, _, row, delay = max(choices)
        ask(row, delay)

    # Arrival at minute 10 has a separate local verdict. A shorter wait
    # can preserve an accepted response, but can also rescue a rejected one.
    inferred = {row: plausible(row) for row in _PRIMARY}
    for d in (1, 10, 9, 0):
        for row, parent in _PARENT.items():
            if base(row) is not True or len(plausible(row)) <= 1:
                continue
            if d == 10 and inferred[parent] and all(10 in w for w in inferred[parent]):
                continue
            ask(row, d)

    for row, parent in _PARENT.items():
        options = plausible(row)
        inherited = tuple(
            w
            for w in options
            if any(p <= w and w - {10} == p - {10} for p in inferred[parent])
        )
        if inherited and any(facts[row]):
            options = inherited
        inferred[row] = options

    def classify(row, bots):
        if row is None:
            return False
        if bots in facts[row]:
            return _unique(facts[row][bots])
        baseline = base(row)
        if baseline is False or not bots:
            return baseline
        if baseline is None:
            return None
        return _unique(w.isdisjoint(bots) for w in inferred[row])

    def predict(ticket):
        return _unique(classify(*_describe(ticket, use)) for use in count_zero)

    return predict
