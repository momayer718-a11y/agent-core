"""Score a frozen table in issue order, even when some answers were withheld."""

import re

_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,63}")
_FIELDS = frozenset(("proposal", "outcome", "hold"))


def _check(row: dict) -> None:
    if (type(row) is not dict or len(row) != 3 or any(type(k) is not str for k in row)
            or row.keys() != _FIELDS):
        raise ValueError("invalid row fields")
    for field in ("proposal", "outcome"):
        value = row[field]
        if value is not None and (type(value) is not str or not _ID.fullmatch(value)):
            raise ValueError(f"invalid {field}")
    if type(row["hold"]) is not bool:
        raise ValueError("hold must be a boolean")


def score(rows: list[dict]) -> dict:
    """Return every possible first error position (one-based) and observed counts.

    A pending outcome can match or differ independently. An unanswered row
    keeps its position but cannot be wrong. Holds never erase the original
    proposal. Only observed mismatches and matches contribute to saved and cost.
    """
    if type(rows) is not list:
        raise ValueError("rows must be a list")
    first = []
    correct = wrong = pending = unanswered = 0
    withheld = saved = cost = 0
    for index, row in enumerate(rows, 1):
        _check(row)
        proposal, outcome, hold = row["proposal"], row["outcome"], row["hold"]
        if proposal is None:
            unanswered += 1
            continue
        withheld += hold
        if outcome == proposal:
            correct += 1
            cost += hold
            continue
        # A prior known error rules out this position, even if it was held.
        if wrong == 0:
            first.append(index)
        if outcome is None:
            pending += 1
        else:
            wrong += 1
            saved += hold
    return {"first": first, "may_be_clean": wrong == 0, "correct": correct,
            "wrong": wrong, "pending": pending, "withheld": withheld, "saved": saved,
            "cost": cost, "unanswered": unanswered}
