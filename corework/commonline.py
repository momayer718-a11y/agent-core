"""Feasibility of a single fixed return line for all observed consumptions."""

import re

_MAX = (1 << 63) - 1
_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,63}")


def _name(value):
    if type(value) is not str or not _ID.fullmatch(value):
        raise ValueError("invalid identifier")
    return value


def _tick(value):
    if type(value) is not int or not 0 <= value <= _MAX:
        raise ValueError("expected a nonnegative signed 64-bit tick")
    return value


def _pair(value):
    if type(value) is not list or len(value) != 2:
        raise ValueError("expected a two-element list")
    return value


def _prepare(takes, releases, windows, through):
    if any(type(table) is not dict for table in (takes, releases, windows, through)):
        raise ValueError("expected four objects")
    if not windows:
        raise ValueError("no declared sources")
    demand = sorted((_tick(t), _name(key)) for key, t in takes.items())
    groups = {source: [] for source in windows}
    for source, window in windows.items():
        _name(source)
        low, high = _pair(window)
        if _tick(low) > _tick(high):
            raise ValueError("reversed delay window")
        if demand and demand[-1][0] > _MAX - high:
            raise ValueError("return deadline overflow")
    for key, record in releases.items():
        if _name(key) in takes:
            raise ValueError("return and consumption identifiers must not overlap")
        source, t = _pair(record)
        if _name(source) not in windows:
            raise ValueError("unknown return source")
        groups[source].append((_tick(t), key))
    for source, t in through.items():
        if _name(source) not in windows:
            raise ValueError("unknown completeness source")
        _tick(t)
    return demand, groups


def _allocate(demand, supply, low, high, complete):
    # Deadlines and earliest dates increase together on one fixed line.
    # An unused return before the current start can never help a later item.
    chosen = {}
    cursor = 0
    for t, key in demand:
        if t + high > complete:
            break
        while cursor < len(supply) and supply[cursor][0] < t + low:
            cursor += 1
        if cursor == len(supply) or supply[cursor][0] > t + high:
            return None
        chosen[key] = supply[cursor][1]
        cursor += 1
    return chosen


def stable(takes: dict, releases: dict, windows: dict, through: dict) -> dict:
    """Return one possible allocation per declared source, or None if impossible.

    Windows and completeness ticks are inclusive. An entry with value None
    inside an allocation reserves an independent possible late return. This
    option takes precedence over using any known return for an open item.
    """
    demand, groups = _prepare(takes, releases, windows, through)
    keys = sorted(takes)
    answer = {}
    for source in sorted(windows):
        low, high = windows[source]
        supply = groups[source]
        supply.sort()
        chosen = _allocate(demand, supply, low, high, through.get(source, -1))
        answer[source] = None if chosen is None else {k: chosen.get(k) for k in keys}
    return answer
