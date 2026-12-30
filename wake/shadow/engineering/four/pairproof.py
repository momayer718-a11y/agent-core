"""A deterministic full assignment under one additional restriction."""

from collections import deque
import re

_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,63}")


def _identifier(value):
    if type(value) is not str or not _ID.fullmatch(value):
        raise ValueError("invalid ID")


def _choices(values):
    if type(values) is not list:
        raise ValueError("expected a list of return IDs")
    seen = set()
    for v in values:
        _identifier(v)
        if v in seen:
            raise ValueError("duplicate return ID in a list")
        seen.add(v)
    return seen


def _layers(edges, chosen, owner):
    """Breadth-first distances to the shortest free return, one hop per take."""
    inf = len(edges) + 1
    depth = {u: inf if u in chosen else 0 for u in edges}
    queue = deque(u for u in edges if u not in chosen)
    limit = inf
    while queue:
        u = queue.popleft()
        step = depth[u] + 1
        if step > limit:
            continue
        for v in edges[u]:
            other = owner.get(v)
            if other is None:
                limit = step
            elif step < limit and depth[other] == inf:
                depth[other] = step
                queue.append(other)
    return depth, limit


def _augment(root, cursors, depth, limit, chosen, owner):
    """Search the layered graph with an explicit stack and flip one path."""
    stack = [root]
    while stack:
        u = stack[-1]
        step = depth[u] + 1
        for v in cursors[u]:
            other = owner.get(v)
            if other is None and step == limit:
                # The previous return at each take is the edge into its parent.
                for take in reversed(stack):
                    old = chosen.get(take)
                    chosen[take] = v
                    owner[v] = take
                    depth[take] = limit
                    v = old
                return
            if other is not None and step < limit and depth[other] == step:
                stack.append(other)
                break
        else:
            depth[u] = limit
            stack.pop()


def witness(options: dict[str, list[str]], focus: str, allowed: list[str]) -> dict[str, str] | None:
    """Cover every take using distinct returns and restrict focus to allowed.

    The two namespaces may overlap. Invalid inputs raise ValueError even when
    no assignment could work. None means infeasible under the supplied edges.
    A witness does not establish actual delivery or any authority to act.
    """
    if type(options) is not dict:
        raise ValueError("options must be a dictionary")
    _identifier(focus)
    if focus not in options:
        raise ValueError("unknown focus")
    subset = _choices(allowed)
    graph = {}
    for u, values in options.items():
        _identifier(u)
        choices = _choices(values)
        if u == focus:
            if not subset <= choices:
                raise ValueError("allowed is not a subset")
            choices = subset
        graph[u] = sorted(choices)
    if not all(graph.values()):
        return None
    edges = {u: graph[u] for u in sorted(graph)}
    chosen, owner = {}, {}
    while len(chosen) < len(edges):
        depth, limit = _layers(edges, chosen, owner)
        if limit > len(edges):
            return None
        cursors = {u: iter(vs) for u, vs in edges.items()}
        for u in edges:
            if u not in chosen:
                _augment(u, cursors, depth, limit, chosen, owner)
    return {u: chosen[u] for u in edges}
