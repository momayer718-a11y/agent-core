"""Audit equal local signals and the waiting times recorded for them."""

import re


_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,63}")
_FIELDS = frozenset(("id", "signal", "action"))
_MAX = (1 << 63) - 1


def _tick(value):
    if type(value) is not int or not 0 <= value <= _MAX:
        raise ValueError("expected a nonnegative 63-bit integer")


def _signal(table):
    if type(table) is not list:
        raise ValueError("signal must be a list of rows")
    frozen = []
    for row in table:
        if type(row) is not list:
            raise ValueError("signal row must be a list")
        for value in row:
            if value is not None:
                _tick(value)
        frozen.append(tuple(row))
    return tuple(frozen)


def groups(rows):
    """Count exact signal groups and mismatches for their best fixed actions.

    first names the group's first row and the earliest subsequent dissent
    encountered in input order. Identifiers do not participate in grouping.
    """
    if type(rows) is not list:
        raise ValueError("rows must be a list")
    seen = set()
    buckets = {}
    first = None
    for row in rows:
        if (type(row) is not dict or any(type(k) is not str for k in row)
                or row.keys() != _FIELDS):
            raise ValueError("expected id, signal and action")
        name = row["id"]
        if type(name) is not str or not _ID.fullmatch(name) or name in seen:
            raise ValueError("invalid or duplicate id")
        seen.add(name)
        action = row["action"]
        _tick(action)
        key = _signal(row["signal"])
        if key not in buckets:
            buckets[key] = (name, action, {action: 1})
        else:
            head, initial, counts = buckets[key]
            if first is None and action != initial:
                first = [head, name]
            counts[action] = counts.get(action, 0) + 1

    repeated = conflicts = 0
    minimum = len(rows)
    for _, _, counts in buckets.values():
        mode = max(counts.values())
        if len(counts) > 1:
            conflicts += 1
        if len(counts) > 1 or mode > 1:
            repeated += 1
        minimum -= mode
    return {"groups": len(buckets), "repeated": repeated, "conflicts": conflicts,
            "minimum": minimum, "first": first}
