"""Determine which results need review after changes to a dependency DAG."""

from collections import deque
from re import fullmatch


def _identifier(value: object) -> str:
    if type(value) is not str or not fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,63}", value):
        raise ValueError("Invalid dependency ID")
    return value


def _dependents(graph: dict[str, list[str]]) -> dict[str, list[str]]:
    """Validate the entire snapshot and return its sorted reverse adjacency."""
    if type(graph) is not dict or not graph:
        raise ValueError("Expected a nonempty dependency graph")
    children: dict[str, list[str]] = {key: [] for key in sorted(map(_identifier, graph))}
    pending = {}
    for item in children:
        parents = graph[item]
        if type(parents) is not list:
            raise ValueError("Direct dependencies must be a list")
        seen = set()
        for parent in parents:
            if _identifier(parent) not in children:
                raise ValueError("Missing dependency")
            if parent in seen:
                raise ValueError("Duplicate dependency")
            seen.add(parent)
            children[parent].append(item)
        pending[item] = len(parents)

    ready = deque(item for item, count in pending.items() if not count)
    visited = 0
    while ready:
        visited += 1
        for item in children[ready.popleft()]:
            pending[item] -= 1
            if not pending[item]:
                ready.append(item)
    if visited != len(graph):
        raise ValueError("Dependency cycle")
    return children


def impact(
    graph: dict[str, list[str]], changed: list[str]
) -> dict[str, list[str] | dict[str, list[str]]]:
    """Return affected IDs, unaffected IDs and one shortest path per affected ID.

    graph maps each ID to its direct prerequisites. Changes include the sources
    themselves. Repeated sources are harmless. Equal-length paths are ordered
    by their entire ID sequence. Invalid JSON structures or graphs raise ValueError.
    """
    children = _dependents(graph)
    if type(changed) is not list:
        raise ValueError("Changes must be a list")
    sources = sorted(set(map(_identifier, changed)))
    if any(key not in children for key in sources):
        raise ValueError("Unknown change source")

    # Sorted roots and children keep every BFS level in full path order.
    paths = {key: [key] for key in sources}
    queue = deque(sources)
    while queue:
        source = queue.popleft()
        for item in children[source]:
            if item not in paths:
                paths[item] = [*paths[source], item]
                queue.append(item)

    affected = [key for key in children if key in paths]
    return {
        "affected": affected,
        "unaffected": [key for key in children if key not in paths],
        "paths": {key: paths[key] for key in affected},
    }
