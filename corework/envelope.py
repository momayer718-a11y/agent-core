"""Closed historical ranges for integer channels and their signed differences."""

import re


_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,63}")
_FIELDS = frozenset(("channels", "low", "high"))


def _check_row(row):
    if type(row) is not dict or not row:
        raise ValueError("expected a nonempty reading")
    for key, value in row.items():
        if type(key) is not str or not _ID.fullmatch(key):
            raise ValueError("invalid channel name")
        if type(value) is not int:
            raise ValueError("readings must be integers")


def _subsets(keys):
    """Generate the canonical order, including prefixes before longer lists."""
    names = sorted(keys)
    for i, first in enumerate(names):
        yield [first]
        for j in range(i + 1, len(names)):
            yield [first, names[j]]


def _value(row, channels):
    first = row[channels[0]]
    return first if len(channels) == 1 else first - row[channels[1]]


def bounds(rows: list[dict[str, int]]) -> list[dict]:
    """Summarize nonempty readings over exactly the same set of channels."""
    if type(rows) is not list or not rows:
        raise ValueError("expected a nonempty list of readings")
    for row in rows:
        _check_row(row)
        if row.keys() != rows[0].keys():
            raise ValueError("channel set changed")

    result = []
    for channels in _subsets(rows[0]):
        values = (_value(row, channels) for row in rows)
        low = high = next(values)
        for value in values:
            if value < low:
                low = value
            elif value > high:
                high = value
        result.append({"channels": channels, "low": low, "high": high})
    return result


def breaches(profile: list[dict], current: dict[str, int]) -> list[list[str]]:
    """Check the complete profile shape and return strict range violations.

    The input profile need not come with its original readings. This checks
    structural consistency only. A return value makes no safety guarantee.
    """
    _check_row(current)
    count = len(current)
    if type(profile) is not list or len(profile) != count * (count + 1) // 2:
        raise ValueError("profile size does not match the channel set")

    outside = []
    for item, expected in zip(profile, _subsets(current), strict=True):
        if type(item) is not dict or item.keys() != _FIELDS:
            raise ValueError("invalid profile fields")
        channels = item["channels"]
        if (type(channels) is not list or len(channels) != len(expected)
                or any(type(name) is not str for name in channels) or channels != expected):
            raise ValueError("profile channels are incomplete or out of order")
        low, high = item["low"], item["high"]
        if type(low) is not int or type(high) is not int or low > high:
            raise ValueError("invalid closed interval")
        if not low <= _value(current, expected) <= high:
            outside.append(expected)
    return outside
