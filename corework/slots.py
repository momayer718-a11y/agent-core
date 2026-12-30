"""Read-only service occupancy for a complete set of timing rows."""

import re

_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,63}")
_LIMIT = (1 << 63) - 1


def occupancy(times: dict[str, list[int]], capacity: int) -> dict:
    """Measure service on half-open intervals [start, finish).

    Each row is [submitted, start, finish]. A finish at the instant of
    another start releases its place first. The witness includes *all*
    jobs in service at the first overload. Invalid input raises ValueError.

    >>> occupancy({"x": [0, 1, 3], "a": [1, 2, 4]}, 1)
    {'peak': 2, 'busy': 3, 'area': 4, 'over': 1, 'first': 2, 'witness': ['a', 'x']}
    >>> occupancy({"x": [0, 1, 3], "a": [1, 3, 4]}, 1)
    {'peak': 1, 'busy': 3, 'area': 3, 'over': 0, 'first': None, 'witness': []}
    >>> occupancy({}, 1)
    {'peak': 0, 'busy': 0, 'area': 0, 'over': 0, 'first': None, 'witness': []}
    """
    if type(capacity) is not int or not 1 <= capacity <= _LIMIT:
        raise ValueError("invalid capacity")
    if type(times) is not dict:
        raise ValueError("times must be an object")

    changes = {}
    for key, row in times.items():
        if type(key) is not str or not _ID.fullmatch(key):
            raise ValueError("invalid job ID")
        if type(row) is not list or len(row) != 3:
            raise ValueError("expected three times per job")
        if any(type(t) is not int or not 0 <= t <= _LIMIT for t in row):
            raise ValueError("invalid time")
        submitted, start, finish = row
        if not submitted <= start < finish:
            raise ValueError("unordered times or empty service")
        changes[start] = changes.get(start, 0) + 1
        changes[finish] = changes.get(finish, 0) - 1

    active = previous = peak = busy = area = over = 0
    first = None
    for tick in sorted(changes):
        # The preceding count applies to the entire span ending at tick.
        span = tick - previous
        area += active * span
        if active:
            busy += span
        if active > capacity:
            over += span
            if first is None:
                first = previous
        active += changes[tick]
        peak = max(peak, active)
        previous = tick

    witness = []
    if first is not None:
        witness = sorted(key for key, (_, a, b) in times.items() if a <= first < b)
    return {"peak": peak, "busy": busy, "area": area, "over": over,
            "first": first, "witness": witness}
