"""Locate the upstream blockers in a complete, read-only dependency graph."""

from graphlib import CycleError, TopologicalSorter
import re

_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,63}")


def _checked_ids(values: list[str], graph: dict[str, list[str]]) -> set[str]:
    if type(values) is not list:
        raise ValueError("expected a list of IDs")
    seen = set()
    for key in values:
        if type(key) is not str or key not in graph:
            raise ValueError("invalid or unknown ID")
        if key in seen:
            raise ValueError("duplicate ID")
        seen.add(key)
    return seen


def locate(graph: dict[str, list[str]], unavailable: list[str]) -> dict[str, list[str]]:
    """Return each item's sorted upstream blockers, including itself if first.

    graph maps every item to its direct prerequisites. unavailable need not
    include descendants. Recompute with the full updated input after changes:
    a local problem can be hidden behind earlier blockers. No action is taken.
    Invalid structure, unknown IDs, duplicates and cycles raise ValueError.

    >>> graph = {"job": ["a", "b"], "a": [], "b": []}
    >>> locate(graph, ["job", "b", "a"])["job"]
    ['a', 'b']
    >>> locate(graph, ["job"])["job"]
    ['job']
    """
    if type(graph) is not dict or not graph:
        raise ValueError("expected a non-empty dependency graph")
    if any(type(key) is not str or not _ID.fullmatch(key) for key in graph):
        raise ValueError("invalid graph ID")
    missing = _checked_ids(unavailable, graph)
    for deps in graph.values():
        _checked_ids(deps, graph)

    # Validate the whole graph before expanding any potentially wide lists.
    try:
        order = tuple(TopologicalSorter(graph).static_order())
    except CycleError:
        raise ValueError("dependency cycle") from None

    result: dict[str, list[str]] = {key: [] for key in sorted(graph)}
    for key in order:
        deps = graph[key]
        if len(deps) == 1:
            result[key] = result[deps[0]].copy()
        elif deps:
            roots = set()
            for dep in deps:
                roots.update(result[dep])
            result[key] = sorted(roots)
        if not result[key] and key in missing:
            result[key] = [key]
    return result
