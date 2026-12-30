"""Discover tested versions with a complete, usable chain of exact dependencies."""

import re
from collections import defaultdict

_FIELDS = frozenset({"id", "capability", "requires", "active", "tested"})
_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,63}")


def _identifier(value: object) -> str:
    if type(value) is not str or not _ID.fullmatch(value):
        raise ValueError("expected an ASCII identifier of length 1 to 64")
    return value


def discover(entries: list[dict[str, object]], capability: str) -> list[str]:
    """Suggest usable version IDs in lexical order for a single catalog snapshot.

    A missing, inactive, untested or cyclic dependency blocks its dependents.
    Repeated requirements name one condition. Invalid records (even unrelated
    ones) or duplicate version IDs raise ValueError. This function does not
    authorize use, run tests, or substitute a version by capability name.
    """
    wanted = _identifier(capability)
    if type(entries) is not list:
        raise ValueError("entries must be a list")

    versions: set[str] = set()
    matches: set[str] = set()
    remaining: dict[str, int] = {}
    dependents: dict[str, list[str]] = defaultdict(list)
    ready: list[str] = []

    for entry in entries:
        if type(entry) is not dict or entry.keys() != _FIELDS:
            raise ValueError("invalid catalog entry fields")
        version = _identifier(entry["id"])
        name = _identifier(entry["capability"])
        if version in versions:
            raise ValueError("duplicate version ID")
        versions.add(version)
        requires = entry["requires"]
        if type(requires) is not list:
            raise ValueError("requires must be a list of version IDs")
        parents = {_identifier(item) for item in requires}
        if type(entry["active"]) is not bool or type(entry["tested"]) is not bool:
            raise ValueError("active and tested must be booleans")
        if not (entry["active"] and entry["tested"]):
            continue
        if name == wanted:
            matches.add(version)
        remaining[version] = len(parents)
        if not parents:
            ready.append(version)
        for parent in parents:
            dependents[parent].append(version)

    # Only a confirmed version discharges a requirement. Missing parents never
    # enter the worklist, and a cycle cannot supply its own first confirmation.
    result = []
    while ready:
        version = ready.pop()
        if version in matches:
            result.append(version)
        for child in dependents.get(version, ()):
            remaining[child] -= 1
            if remaining[child] == 0:
                ready.append(child)
    return sorted(result)
