"""Enumerate time-compatible receipts without assigning or consuming them."""

from bisect import bisect_left, bisect_right
import re


_MAX = (1 << 63) - 1
_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,63}")


def _name(value):
    if type(value) is not str or not _ID.fullmatch(value):
        raise ValueError("invalid identifier")


def _tick(value):
    if type(value) is not int or not 0 <= value <= _MAX:
        raise ValueError("invalid time or delay")


def _pair(value):
    if type(value) is not list or len(value) != 2:
        raise ValueError("expected a two-element list")


def links(takes: dict, releases: dict, windows: dict) -> dict[str, list[str]]:
    """Return every observed release within its source's closed delay interval.

    Validate the entire input first, including unused sources. The caller
    handles visibility, completeness and any requirement of exclusive use.
    """
    if any(type(obj) is not dict for obj in (takes, releases, windows)) or not windows:
        raise ValueError("expected three dictionaries and at least one source")

    largest = 0
    for source, span in windows.items():
        _name(source)
        _pair(span)
        low, high = span
        _tick(low)
        _tick(high)
        if low > high:
            raise ValueError("inverted window")
        largest = max(largest, high)

    for key, tick in takes.items():
        _name(key)
        _tick(tick)
        if tick > _MAX - largest:
            raise ValueError("take time plus maximum delay overflows")

    for key, receipt in releases.items():
        _name(key)
        _pair(receipt)
        source, tick = receipt
        _name(source)
        _tick(tick)
        if key in takes:
            raise ValueError("take and release identifiers overlap")
        if source not in windows:
            raise ValueError("undeclared source")

    result = {key: [] for key in sorted(takes)}
    if not takes or not releases:
        return result

    by_time = sorted(takes, key=takes.__getitem__)
    times = [takes[key] for key in by_time]
    # For a release at r, all eligible takes lie in [r - high, r - low].
    # Negative search bounds are valid even though observations start at zero.
    for key in sorted(releases):
        source, tick = releases[key]
        low, high = windows[source]
        start = bisect_left(times, tick - high)
        end = bisect_right(times, tick - low)
        for index in range(start, end):
            result[by_time[index]].append(key)
    return result
