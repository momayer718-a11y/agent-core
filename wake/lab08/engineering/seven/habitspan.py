"""Classify deviations from a supplied baseline in decision order."""

import re


_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,63}")
_FIELDS = ("id", "base", "actual")
_LIMIT = (1 << 63) - 1


def _duration(value):
    return type(value) is int and 0 <= value <= _LIMIT


def spans(rows):
    """Return maximal known changes and their immediate neighbors.

    Missing actuals split runs. Only a one-element run bracketed by
    two observed normal choices earns the single flag.
    """
    if type(rows) is not list:
        raise ValueError("expected a list")
    seen = set()
    runs, unknown, normal = [], [], []
    pending = []
    left = "edge"

    def close(right):
        if pending:
            runs.append({"ids": pending, "before": left, "after": right,
                         "single": len(pending) == 1 and left == right == "normal"})

    for row in rows:
        if (type(row) is not dict or len(row) != 3
                or any(type(key) is not str or key not in _FIELDS for key in row)):
            raise ValueError("expected exactly id, base and actual")
        key, base, actual = row["id"], row["base"], row["actual"]
        if type(key) is not str or not _ID.fullmatch(key) or key in seen:
            raise ValueError("invalid or repeated id")
        seen.add(key)
        if not _duration(base) or (actual is not None and not _duration(actual)):
            raise ValueError("invalid duration")

        if actual is not None and actual != base:
            pending.append(key)
            continue
        right = "unknown" if actual is None else "normal"
        close(right)
        pending = []
        (unknown if actual is None else normal).append(key)
        left = right
    close("edge")
    return {"runs": runs, "unknown": unknown, "normal": normal}
