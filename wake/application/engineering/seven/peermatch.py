"""Compare a current observation with each past observation, in input order."""

import re

__all__ = ["compare"]

_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,63}")
_MAX = (1 << 63) - 1


def _check(cells):
    if type(cells) is not list:
        raise ValueError("expected a list of observed values")
    for value in cells:
        if value is not None and (type(value) is not int or not 0 <= value <= _MAX):
            raise ValueError("expected a nonnegative 63-bit integer or None")


def compare(target: list, rows: list) -> list:
    """List all differing positions for every peer, retaining even exact matches.

    None is a known absence at decision time. The caller handles missing
    evidence before passing observations to this function.
    """
    _check(target)
    if type(rows) is not list:
        raise ValueError("expected a list of peers")
    seen = set()
    output = []
    for row in rows:
        if (type(row) is not dict or len(row) != 2 or any(type(k) is not str for k in row)
                or "id" not in row or "values" not in row):
            raise ValueError("expected exactly id and values")
        key = row["id"]
        if type(key) is not str or not _ID.fullmatch(key) or key in seen:
            raise ValueError("invalid or duplicate id")
        seen.add(key)
        values = row["values"]
        _check(values)
        if len(values) != len(target):
            raise ValueError("observation widths differ")
        different = [i for i, other in enumerate(values) if target[i] != other]
        output.append({"id": key, "different": different})
    return output
