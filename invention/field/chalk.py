"""Learn a first-response rule from labelled tickets and hypothetical cases."""

from itertools import product


def _phase(delay):
    # 9 and 11 represent open intervals. 12 is reserved for absence.
    return min(11, max(9, delay))


def _cell(ticket):
    now, events = ticket
    start = min(t for kind, t in events if kind == "C")
    human = robot = 12
    for kind, t in events:
        if kind == "H":
            human = min(human, _phase(t - start))
        elif kind == "A":
            robot = min(robot, _phase(t - start))
    return _phase(now - start), human, robot


def _classify(cell, rule):
    elapsed, human, robot = cell
    human_limit, robot_limit, pending_at_ten = rule
    if human <= human_limit or robot <= robot_limit:
        return False
    if human != 12 or (robot_limit and robot != 12):
        return True
    return elapsed > 10 or (elapsed == 10 and pending_at_ten)


def _probes():
    # Relative times. First separate robot eligibility, completed and pending
    # deadlines. Then check interactions instead of presuming they agree.
    for elapsed, h, a in (
        (23, None, 4),
        (23, 10, None),
        (10, None, None),
        (23, None, 10),
        (23, 13, 4),
        (10, 10, None),
        (10, None, 4),
        (10, None, 10),
        (23, 14, 10),
        (23, 10, 4),
        (23, 10, 10),
        (23, 10, 15),
        (10, 10, 4),
        (10, 10, 10),
    ):
        events = (("C", 7),)
        if h is not None:
            events = (("H", h + 7),) + events
        if a is not None:
            events = events + (("A", a + 7),)
        yield 7 + elapsed, events
    # Stress the assumed first-event reduction with simultaneous replies,
    # repeated messages, a later customer follow-up and an internal note.
    yield 31, (("C", 17), ("H", 20), ("N", 1), ("H", 3), ("C", 3))
    yield 31, (("A", 19), ("C", 14), ("A", 3), ("N", 8), ("C", 3))


def learn(history, desk):
    labels = {}

    def record(ticket, verdict):
        if verdict is not None:
            labels.setdefault(_cell(ticket), set()).add(verdict)

    for ticket, verdict in history:
        record(ticket, verdict)
    for ticket in _probes():
        record(ticket, desk(ticket))

    # Limit 0 means bots are ignored. Other limits are the last timely minute.
    rules = tuple(
        rule
        for rule in product((9, 10), (0, 9, 10), (False, True))
        if all(verdicts == {_classify(cell, rule)} for cell, verdicts in labels.items())
    )
    decisions = {}
    for cell in product((9, 10, 11), (9, 10, 11, 12), (9, 10, 11, 12)):
        votes = labels.get(cell)
        if votes is None:
            votes = {_classify(cell, rule) for rule in rules}
        decisions[cell] = next(iter(votes)) if len(votes) == 1 else None

    def predict(ticket):
        return decisions[_cell(ticket)]

    return predict
