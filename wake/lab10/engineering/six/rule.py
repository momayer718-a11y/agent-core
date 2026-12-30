"""One deterministic map from an immutable local history to a wait.

Each row describes an older job relative to the current arrival:
(age, wait, time to dispatch, time to finish or None, time to notice or None).
No absolute time, machine label, partner, or material parameter enters the map.
"""


def estimate(history):
    if len(history) < 2:
        return 1, 1
    origin = history[0][0]
    period = origin - history[1][0]
    values = [1, 1]
    for j, (before, reading) in enumerate(zip(history, history[1:])):
        age, choice, sent, _, _ = before
        _, next_choice, next_sent, done, _ = reading
        if choice != next_choice or done is None or sent is None:
            continue
        offset = origin - age + sent - j * period
        if offset in (0, 1):
            values[offset] = done - next_sent
    return tuple(values)


def decide(history):
    straight, waiting = estimate(history)
    return int(straight > 1 + waiting)
