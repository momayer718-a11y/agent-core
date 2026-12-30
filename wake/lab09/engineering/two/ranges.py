"""Missing positions within source totals supplied by a trusted caller."""

import re

__all__ = ["gaps"]

_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,63}")
_MAX_TOTAL = (1 << 63) - 1
_FIELDS = frozenset(("source", "position"))


def _source(value: object) -> str:
    if type(value) is not str or _ID.fullmatch(value) is None:
        raise ValueError("invalid source ID")
    return value


def gaps(
    totals: dict[str, int], seen: list[dict[str, object]]
) -> dict[str, list[list[int]]]:
    """Return maximal inclusive gaps, ordered by source and then by position.

    Positions start at one. Repeated observations count once per source.
    Invalid input raises ValueError. Only observed positions are stored.
    Empty gaps mean positional coverage only, not that an effect is verified.
    """
    if type(totals) is not dict or not totals:
        raise ValueError("totals must be a nonempty object")
    if type(seen) is not list:
        raise ValueError("seen must be a list")

    positions: dict[str, set[int]] = {}
    for source, total in totals.items():
        _source(source)
        if type(total) is not int or not 0 <= total <= _MAX_TOTAL:
            raise ValueError("total must be an integer in 0..2**63-1")
        positions[source] = set()

    for row in seen:
        if (type(row) is not dict or row.keys() != _FIELDS
                or any(type(key) is not str for key in row)):
            raise ValueError("each observation requires exactly source and position")
        source = _source(row["source"])
        if source not in positions:
            raise ValueError("unplanned source")
        value = row["position"]
        if type(value) is not int or not 1 <= value <= totals[source]:
            raise ValueError("position outside the source range")
        positions[source].add(value)

    result: dict[str, list[list[int]]] = {}
    for source in sorted(positions):
        missing: list[list[int]] = []
        start = 1
        for value in sorted(positions[source]):
            if start < value:
                missing.append([start, value - 1])
            start = value + 1
        if start <= totals[source]:
            missing.append([start, totals[source]])
        result[source] = missing
    return result
