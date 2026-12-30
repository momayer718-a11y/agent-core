"""Decompose comparable timelines and subtract the first one, in input order."""

import re


_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,63}")
_MAX = (1 << 63) - 1


def decompose(rows):
    """Report preparation, queue, service and total for a shared ready tick."""
    if type(rows) is not list:
        raise ValueError("expected a list")
    result = []
    seen = set()
    baseline = origin = None
    for row in rows:
        if (type(row) is not dict or len(row) != 2
                or any(type(k) is not str or k not in ("id", "times") for k in row)):
            raise ValueError("expected exactly id and times")
        name, times = row["id"], row["times"]
        if type(name) is not str or not _ID.fullmatch(name) or name in seen:
            raise ValueError("invalid or repeated id")
        seen.add(name)
        if (type(times) is not list or len(times) != 4
                or any(type(t) is not int or not 0 <= t <= _MAX for t in times)):
            raise ValueError("expected four unsigned 63-bit ticks")
        ready, sent, start, finish = times
        if not ready <= sent <= start <= finish:
            raise ValueError("decreasing timeline")
        parts = [sent - ready, start - sent, finish - start, finish - ready]
        if baseline is None:
            origin, baseline = ready, parts
        elif ready != origin:
            raise ValueError("different ready ticks")
        delta = [v - ref for v, ref in zip(parts, baseline, strict=True)]
        result.append({"id": name, "parts": parts, "delta": delta})
    return result
