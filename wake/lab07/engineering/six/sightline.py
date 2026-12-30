"""Local evidence at one decision, reconstructed from complete earlier jobs."""

_LIMIT = (1 << 63) - 1


def _tick(value):
    if type(value) is not int or not 0 <= value <= _LIMIT:
        raise ValueError("expected a nonnegative 63-bit integer")


def frame(past: list[list[int]], at: int) -> list[list[int | None]]:
    """Return ages, chosen waits and visible elapsed times in arrival order.

    Each input row is [arrive, wait, send, done, known]. Submissions and
    receipts at the decision tick are visible. A completion without a receipt
    hides both the completion duration and the receipt delay from arrival.

    >>> frame([], 0)
    []
    >>> frame([[1, 4, 8, 9, 12], [3, 0, 3, 5, 5]], 5)
    [[4, 4, None, None, None], [2, 0, 0, 2, 2]]
    >>> frame([[1, 1, 4, 5, 9]], 5)
    [[4, 1, 3, None, None]]
    >>> frame([[1, 1, 4, 5, 9]], 9)
    [[8, 1, 3, 4, 8]]
    """
    _tick(at)
    if type(past) is not list:
        raise ValueError("expected a list of earlier jobs")
    previous = -1
    result = []
    for row in past:
        if type(row) is not list or len(row) != 5:
            raise ValueError("expected a five-element job")
        for value in row:
            _tick(value)
        arrive, wait, send, done, known = row
        if not previous < arrive < at:
            raise ValueError("expected increasing arrivals strictly before the decision")
        if not arrive + wait <= send < done <= known:
            raise ValueError("invalid job chronology")
        result.append([at - arrive, wait, send - arrive if send <= at else None,
                       done - arrive if known <= at else None,
                       known - arrive if known <= at else None])
        previous = arrive
    return result
