"""A reader sees only its own earlier arrivals, actions and returns."""


def next_wait(history, arrival, length=3):
    """Return a zero or one beat wait. A length of None keeps yielding.

    The caller supplies neither a queue reading nor another worker's records.
    No clock phase, calendar index or worker label is used.
    """
    best = None
    credit = 0
    for arrived, submitted, finished in history:
        if not arrived <= submitted < finished <= arrival or submitted - arrived not in (0, 1):
            raise ValueError("invalid local history")
        elapsed = finished - submitted
        if arrived == submitted:
            credit = length if best is not None and elapsed > best + 1 else 0
        elif best is None or elapsed > best:
            credit = 0
        elif credit is not None:
            credit = max(0, credit - 1)
        best = elapsed if best is None else min(best, elapsed)
    return int(credit != 0)
