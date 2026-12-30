"""Read-only exposure through alternative sets of prerequisites."""

from graphlib import CycleError, TopologicalSorter
import re

_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,63}")


def _members(values: list[str], plan: dict[str, list[list[str]]]) -> frozenset[str]:
    if type(values) is not list:
        raise ValueError("expected an ID list")
    if any(type(key) is not str or key not in plan for key in values):
        raise ValueError("invalid or unknown ID")
    group = frozenset(values)
    if len(group) != len(values):
        raise ValueError("duplicate ID")
    return group


def affected(ways: dict[str, list[list[str]]], suspect: list[str]) -> list[str]:
    """Return sorted IDs that are suspect or have lost every alternative.

    Each nonempty inner list requires all its members. One intact list is
    enough. An empty outer list denotes an independent leaf. Invalid inputs
    and cycles across any alternatives raise ValueError. No action is taken.

    >>> plan = {"a": [], "b": [], "c": [], "job": [["a", "b"], ["c"]]}
    >>> affected(plan, ["b"])
    ['b']
    >>> affected(plan, ["c", "a"])
    ['a', 'c', 'job']
    """
    if type(ways) is not dict or not ways:
        raise ValueError("expected a non-empty plan")
    if any(type(key) is not str or not _ID.fullmatch(key) for key in ways):
        raise ValueError("invalid plan ID")
    lost = set(_members(suspect, ways))

    # Check even unused alternatives. Overlap across distinct groups is valid.
    order = TopologicalSorter()
    for key, alternatives in ways.items():
        if type(alternatives) is not list:
            raise ValueError("expected a list of alternatives")
        seen = set()
        deps = set()
        for option in alternatives:
            group = _members(option, ways)
            if not group or group in seen:
                raise ValueError("empty or duplicate alternative")
            seen.add(group)
            deps.update(group)
        order.add(key, *deps)

    try:
        for key in order.static_order():
            options = ways[key]
            if options and all(not lost.isdisjoint(group) for group in options):
                lost.add(key)
    except CycleError:
        raise ValueError("dependency cycle") from None
    return sorted(lost)
