"""Partition prior cases using event time and a separate audit cutoff."""

import re


_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,63}")
_FIELDS = frozenset(("id", "at", "receipt"))
_MAX = (1 << 63) - 1


def _tick(value):
    if type(value) is not int or not 0 <= value <= _MAX:
        raise ValueError("expected a nonnegative 63-bit integer")
    return value


def _validate(rows):
    if type(rows) is not list:
        raise ValueError("expected a list of cases")
    seen = set()
    for row in rows:
        if (type(row) is not dict
                or any(type(key) is not str for key in row)
                or row.keys() != _FIELDS):
            raise ValueError("invalid case fields")
        name = row["id"]
        if type(name) is not str or not _ID.fullmatch(name) or name in seen:
            raise ValueError("invalid or duplicate case id")
        seen.add(name)
        start = _tick(row["at"])
        receipt = row["receipt"]
        if receipt is not None:
            if type(receipt) is not list or len(receipt) != 2:
                raise ValueError("expected a pair of receipt times")
            formed = _tick(receipt[0])
            received = _tick(receipt[1])
            if formed < start or received < formed:
                raise ValueError("inconsistent case times")


def pool(rows, at, before):
    """Return four stable lists of ids. Validate even excluded or unseen rows.

    Events at the decision are excluded. A conclusion formed at the decision
    is usable if its receipt is strictly before the audit cutoff.
    """
    _tick(at)
    _tick(before)
    _validate(rows)
    result = {"ready": [], "pending": [], "late": [], "excluded": []}
    for row in rows:
        receipt = row["receipt"]
        if row["at"] >= at:
            bucket = "excluded"
        elif receipt is None or receipt[1] >= before:
            bucket = "pending"
        elif receipt[0] > at:
            bucket = "late"
        else:
            bucket = "ready"
        result[bucket].append(row["id"])
    return result
