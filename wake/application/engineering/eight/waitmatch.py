"""Report differences in the declared background of each action."""

import re

__all__ = ["compare"]

_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,63}")
_MAX = (1 << 63) - 1


def _identifier(value):
    if type(value) is not str or _ID.fullmatch(value) is None:
        raise ValueError("invalid identifier")


def _fields(values):
    if type(values) is not dict:
        raise ValueError("expected a dictionary of inputs")
    for name, value in values.items():
        _identifier(name)
        if type(value) is not int or not 0 <= value <= _MAX:
            raise ValueError("expected a nonnegative 63-bit integer")


def compare(target: dict, rows: list) -> list:
    """Return each action in order with its sorted missing, extra or changed keys.

    Equal declarations do not establish that all relevant inputs were recorded.
    """
    _fields(target)
    if type(rows) is not list:
        raise ValueError("expected a list of actions")
    seen = set()
    result = []
    for row in rows:
        if (type(row) is not dict or len(row) != 2 or any(type(k) is not str for k in row)
                or "id" not in row or "inputs" not in row):
            raise ValueError("expected exactly id and inputs")
        action = row["id"]
        _identifier(action)
        if action in seen:
            raise ValueError("duplicate action")
        seen.add(action)
        values = row["inputs"]
        _fields(values)
        # Missing keys yield None, which the input validator excludes as a value.
        diff = [key for key, value in target.items() if values.get(key) != value]
        diff.extend(key for key in values if key not in target)
        diff.sort()
        result.append({"id": action, "different": diff})
    return result
