"""Pure point-in-time projection of observations using strict arrival cutoffs."""

import re

__all__ = ["snapshot"]

_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,63}")
_FIELDS = frozenset(("source", "tick", "seen", "value"))


def snapshot(records: list[dict[str, object]], cutoff: int) -> dict[str, dict[str, object]]:
    """Copy the latest event per source among rows with seen < cutoff.

    The newest visible tick alone must agree on its value. Replays keep the
    earliest arrival. Malformed rows are invalid even if they arrive later.
    """
    if type(cutoff) is not int or cutoff < 0:
        raise ValueError("cutoff must be a nonnegative integer")
    if type(records) is not list:
        raise ValueError("records must be a list")

    latest: dict[str, tuple[int, int, int]] = {}
    conflicts: set[str] = set()
    for row in records:
        if (type(row) is not dict or row.keys() != _FIELDS
                or any(type(key) is not str for key in row)):
            raise ValueError("expected source, tick, seen and value")
        source, tick = row["source"], row["tick"]
        seen, value = row["seen"], row["value"]
        if type(source) is not str or _ID.fullmatch(source) is None:
            raise ValueError("invalid source")
        if (type(tick) is not int or type(seen) is not int or type(value) is not int
                or tick < 0 or seen < tick):
            raise ValueError("invalid event time, arrival time or value")
        if seen >= cutoff:
            continue

        old = latest.get(source)
        if old is None or tick > old[0]:
            latest[source] = (tick, seen, value)
            conflicts.discard(source)
        elif tick == old[0]:
            if value != old[2]:
                conflicts.add(source)
            elif seen < old[1]:
                latest[source] = (tick, seen, value)

    # A later row in this unordered batch can supersede an earlier conflict.
    if conflicts:
        raise ValueError("conflicting values at a latest visible tick")
    result: dict[str, dict[str, object]] = {}
    for source in sorted(latest):
        tick, seen, value = latest[source]
        result[source] = {"source": source, "tick": tick, "seen": seen, "value": value}
    return result
