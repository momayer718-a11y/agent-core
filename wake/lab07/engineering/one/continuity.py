"""Project a complete plan snapshot into ordered, ID-only handoff queues."""

import re
from typing import TypeGuard

_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,63}")
_BAD_TEXT = re.compile(r"[\x00-\x08\x0a-\x1f\x7f-\x9f\u2028\u2029\ud800-\udfff]")
_FIELDS = frozenset(("id", "title", "state", "depends", "reason"))
_ROUTE = {
    "todo": "next",
    "stale": "next",
    "submitted": "review",
    "verified": "reusable",
    "unknown": "hold",
    "blocked": "hold",
    "conflict": "hold",
}


def _identifier(value: object) -> TypeGuard[str]:
    return type(value) is str and _ID.fullmatch(value) is not None


def _line(value: object) -> TypeGuard[str]:
    return type(value) is str and _BAD_TEXT.search(value) is None


def _plan(rows: object) -> dict[str, tuple[str, list[str]]]:
    if type(rows) is not list or not rows:
        raise ValueError("expected a non-empty plan list")
    plan = {}
    for index, row in enumerate(rows):
        if type(row) is not dict or row.keys() != _FIELDS:
            raise ValueError(f"row {index}: invalid fields")
        key, state, deps = row["id"], row["state"], row["depends"]
        if not _identifier(key) or key in plan:
            raise ValueError(f"row {index}: invalid or duplicate id")
        if not _line(row["title"]) or not row["title"].strip() or not _line(row["reason"]):
            raise ValueError(f"row {index}: invalid title or reason")
        if type(state) is not str or state not in _ROUTE:
            raise ValueError(f"row {index}: invalid state")
        if type(deps) is not list or not all(_identifier(dep) for dep in deps):
            raise ValueError(f"row {index}: invalid dependencies")
        if len(set(deps)) != len(deps):
            raise ValueError(f"row {index}: duplicate dependency")
        plan[key] = state, deps
    return plan


def handoff(rows: list[dict[str, object]]) -> dict[str, bool | list[str]]:
    """Classify a snapshot without executing actions or changing its rows.

    Each row has id, title, state, depends and reason. A row can leave hold
    only if all its ancestors are verified. next includes stale work needing
    rechecks. review requires an independent reviewer. Only reusable counts
    towards completion. Invalid rows, missing references and cycles raise
    ValueError. The caller must supply the full plan and its current states.

    >>> check = {"id": "a", "title": "Check", "state": "submitted", "depends": [], "reason": ""}
    >>> handoff([check])["review"]
    ['a']
    """
    plan = _plan(rows)
    children: dict[str, list[str]] = {key: [] for key in plan}
    remaining = {}
    for key, (_, deps) in plan.items():
        remaining[key] = len(deps)
        for dep in deps:
            if dep not in plan:
                raise ValueError("missing dependency")
            children[dep].append(key)

    # Visit every component, including held work, so no cycle can be hidden.
    ready = [key for key in plan if not remaining[key]]
    route = {}
    while ready:
        key = ready.pop()
        state, deps = plan[key]
        usable = all(route[dep] == "reusable" for dep in deps)
        route[key] = _ROUTE[state] if usable else "hold"
        for child in children[key]:
            remaining[child] -= 1
            if remaining[child] == 0:
                ready.append(child)
    if len(route) != len(plan):
        raise ValueError("dependency cycle")

    # Traversal order may differ from the caller's plan order.
    groups: dict[str, list[str]] = {k: [] for k in ("next", "hold", "reusable", "review")}
    for key in plan:
        groups[route[key]].append(key)
    return {"complete": len(groups["reusable"]) == len(plan), **groups}
