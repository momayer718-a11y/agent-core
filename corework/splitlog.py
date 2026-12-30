"""Project evidence from two runs at an exclusive receipt cutoff."""

import re

__all__ = ["asof"]

_LIMIT = (1 << 63) - 1
_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,63}")
_FIELDS = frozenset(("arm", "id", "kind", "value", "seen"))
_KINDS = frozenset(("arrive", "wait", "send", "done", "known"))


def _number(value: object) -> int:
    if type(value) is not int or not 0 <= value <= _LIMIT:
        raise ValueError("expected an unsigned 63-bit integer")
    return value


def _check(events: list, before: int) -> int:
    seen_keys = set()
    previous = -1
    end = 0
    for row in events:
        if (type(row) is not dict or len(row) != len(_FIELDS)
                or any(type(k) is not str for k in row) or row.keys() != _FIELDS):
            raise ValueError("invalid evidence fields")
        arm, job, kind = row["arm"], row["id"], row["kind"]
        if type(arm) is not str or arm not in ("left", "right"):
            raise ValueError("invalid arm")
        if type(job) is not str or not _ID.fullmatch(job):
            raise ValueError("invalid job identifier")
        if type(kind) is not str or kind not in _KINDS:
            raise ValueError("invalid evidence kind")
        val = _number(row["value"])
        seen = _number(row["seen"])
        if kind != "wait" and val > seen:
            raise ValueError("event not yet possible at receipt")
        if seen < previous:
            raise ValueError("receipts out of order")
        previous = seen
        key = (arm, job, kind)
        if key in seen_keys:
            raise ValueError("duplicate evidence")
        seen_keys.add(key)
        if seen < before:
            end += 1
    return end


def asof(events: list[dict], before: int) -> dict[str, dict[str, dict[str, list[int]]]]:
    """Validate the full log, then return only fields received before the cut.

    Evidence is unique per arm, job and field. Only wait is a duration.
    No missing facts are filled in. Cross-field and job checks are external.
    All output containers are fresh. Malformed input raises ValueError.
    """
    if type(events) is not list:
        raise ValueError("expected a list of evidence")
    end = _check(events, _number(before))
    result = {"left": {}, "right": {}}
    for i in range(end):
        row = events[i]
        record = result[row["arm"]].setdefault(row["id"], {})
        record[row["kind"]] = [row["value"], row["seen"]]
    return result
