"""Read-only interval checks at the start of a request tick."""

import re


def _source(value: object) -> None:
    if type(value) is not str or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,63}", value):
        raise ValueError("invalid source ID")


def overdue(reference: dict[str, int], live: dict[str, list[int]], cutoff: int) -> dict[str, list[str]]:
    """Separate silent sources from those with no prior observations.

    reference maps each source to its positive maximum normal interval.
    For each source, live may omit it or supply a strictly increasing list
    of nonnegative ticks before cutoff. Only a gap strictly greater than
    the limit is late. Invalid data raises ValueError. No inputs are changed.
    An interval alone cannot distinguish idle time from a stalled source.
    """
    if type(reference) is not dict or not reference or type(live) is not dict:
        raise ValueError("expected a nonempty reference and a live mapping")
    if type(cutoff) is not int or cutoff < 0:
        raise ValueError("cutoff must be a nonnegative integer")
    for source, limit in reference.items():
        _source(source)
        if type(limit) is not int or limit <= 0:
            raise ValueError("interval limits must be positive integers")
    for source, ticks in live.items():
        _source(source)
        if source not in reference or type(ticks) is not list:
            raise ValueError("expected a list for a known source")
        previous = -1
        for tick in ticks:
            if type(tick) is not int or not previous < tick < cutoff:
                raise ValueError("expected increasing nonnegative ticks before cutoff")
            previous = tick

    late, unknown = [], []
    for source in sorted(reference):
        history = live.get(source)
        if not history:
            unknown.append(source)
        elif cutoff - history[-1] > reference[source]:
            late.append(source)
    return {"late": late, "unknown": unknown}
