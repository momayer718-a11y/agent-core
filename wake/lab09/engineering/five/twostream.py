"""Validate completion receipts and return each arm's strict arrival prefix."""

import re

__all__ = ["as_seen"]

_LIMIT = (1 << 63) - 1
_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,63}")
_FIELDS = frozenset(("arm", "id", "times", "seen"))


def _time(value: object) -> int:
    if type(value) is not int or not 0 <= value <= _LIMIT:
        raise ValueError("expected a nonnegative time below 2**63")
    return value


def _validate(events: list, before: int) -> int:
    known = set()
    last = -1
    end = 0
    for row in events:
        if (type(row) is not dict or any(type(k) is not str for k in row)
                or row.keys() != _FIELDS):
            raise ValueError("invalid receipt fields")
        arm, key = row["arm"], row["id"]
        if type(arm) is not str or arm not in ("base", "trial"):
            raise ValueError("invalid arm")
        if type(key) is not str or not _ID.fullmatch(key):
            raise ValueError("invalid job identifier")
        if (arm, key) in known:
            raise ValueError("duplicate receipt in one arm")
        known.add((arm, key))

        times = row["times"]
        if type(times) is not list or len(times) != 3:
            raise ValueError("expected three times")
        submitted, started, done = map(_time, times)
        seen = _time(row["seen"])
        if not submitted <= started < done <= seen:
            raise ValueError("inconsistent receipt times")
        if seen < last:
            raise ValueError("receipts out of order")
        last = seen
        if seen < before:
            end += 1
    return end


def as_seen(events: list[dict], before: int) -> dict[str, dict[str, list[int]]]:
    """Check the entire stream, then include only receipts with seen < before.

    Arrival ties retain the input order. IDs are unique within each arm, and
    the returned mappings are sorted by job ID. Job membership, release times,
    service requirements and capacity are checked outside this projection.
    Invalid inputs raise ValueError. No mutable input is returned.
    """
    if type(events) is not list:
        raise ValueError("expected a list of receipts")
    end = _validate(events, _time(before))
    result = {"base": {}, "trial": {}}
    for pos in range(end):
        row = events[pos]
        result[row["arm"]][row["id"]] = row["times"].copy()
    return {arm: dict(sorted(items.items())) for arm, items in result.items()}
