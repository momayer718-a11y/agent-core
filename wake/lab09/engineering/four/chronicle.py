"""Validate an arrival-ordered chronicle and project the strict visible prefix."""

import re

__all__ = ["as_seen"]

_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,63}")
_LIMIT = (1 << 63) - 1
_BASE = frozenset(("op", "id", "tick", "seen"))
_NAMED = _BASE | {"source"}


def _identifier(value: object) -> str:
    if type(value) is not str or _ID.fullmatch(value) is None:
        raise ValueError("invalid identifier")
    return value


def _time(value: object) -> int:
    if type(value) is not int or not 0 <= value <= _LIMIT:
        raise ValueError("invalid time")
    return value


def _validate(events: list[dict], before: int) -> int:
    """Validate the whole list, returning the length of its visible prefix."""
    ids: set[str] = set()
    seals: dict[str, int] = {}
    closed = last = -1
    length = 0
    for row in events:
        if type(row) is not dict or any(type(key) is not str for key in row):
            raise ValueError("expected an event object")
        op = row.get("op")
        if type(op) is not str or op not in ("take", "close", "release", "seal"):
            raise ValueError("unknown operation")
        named = op in ("release", "seal")
        if row.keys() != (_NAMED if named else _BASE):
            raise ValueError("invalid event fields")
        name = _identifier(row["id"])
        if name in ids:
            raise ValueError("duplicate event identifier")
        ids.add(name)
        tick = _time(row["tick"])
        seen = _time(row["seen"])
        if seen < tick or seen < last:
            raise ValueError("arrival precedes event or previous arrival")
        last = seen
        if seen < before:
            length += 1

        # Equal arrival times retain the caller's list order. A marker closes
        # the inclusive interval up to its tick, even within this same batch.
        if named:
            source = _identifier(row["source"])
            if tick <= seals.get(source, -1):
                raise ValueError("event within a sealed release interval")
            if op == "seal":
                seals[source] = tick
        else:
            if tick <= closed:
                raise ValueError("event within a closed take interval")
            if op == "close":
                closed = tick
    return length


def as_seen(events: list[dict], before: int) -> dict:
    """Project rows with seen < before after validating every event.

    take/close govern the take stream. release/seal govern one source each.
    The caller checks the separate source registry and the truth of markers.
    Invalid input raises ValueError. The result shares no mutable input.
    """
    if type(events) is not list:
        raise ValueError("events must be a list")
    length = _validate(events, _time(before))
    takes = {}
    releases = {}
    through = {}
    take_through = -1
    for i in range(length):
        row = events[i]
        op, tick = row["op"], row["tick"]
        if op == "take":
            takes[row["id"]] = tick
        elif op == "release":
            releases[row["id"]] = [row["source"], tick]
        elif op == "seal":
            through[row["source"]] = tick
        else:
            take_through = tick
    return {"takes": dict(sorted(takes.items())),
            "releases": dict(sorted(releases.items())),
            "through": dict(sorted(through.items())),
            "take_through": take_through}
