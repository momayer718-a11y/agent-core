"""Return support under exclusive use of returns. No state or I/O."""

from collections import deque
import re

_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,63}")


def _index(options):
    if type(options) is not dict:
        raise ValueError("options must be an object")
    rights = set()
    for key, values in options.items():
        if type(key) is not str or not _ID.fullmatch(key):
            raise ValueError("invalid take ID")
        if type(values) is not list:
            raise ValueError("candidates must be a list")
        if any(type(v) is not str or not _ID.fullmatch(v) for v in values):
            raise ValueError("invalid return ID")
        distinct = set(values)
        if len(distinct) != len(values):
            raise ValueError("duplicate candidate")
        rights.update(distinct)
    takes, returns = sorted(options), sorted(rights)
    index = {key: i for i, key in enumerate(returns)}
    rows = [sorted(index[v] for v in options[key]) for key in takes]
    return takes, returns, rows


def _match(rows, width):
    """Layered augmenting paths. Return the reachable left set on failure."""
    n = len(rows)
    mate = [-1] * n
    owner = [-1] * width
    inf = n + 1
    while True:
        roots = [u for u in range(n) if mate[u] < 0]
        if not roots:
            return mate, owner, []

        depth = [inf] * n
        for u in roots:
            depth[u] = 0
        todo = deque(roots)
        end = inf
        while todo:
            u = todo.popleft()
            if depth[u] >= end:
                break
            for r in rows[u]:
                v = owner[r]
                if v < 0:
                    end = depth[u]
                    break
                if depth[v] == inf:
                    depth[v] = depth[u] + 1
                    todo.append(v)
        if end == inf:
            # All neighbours of reached takes are occupied by reached
            # takes. The unmatched roots make this a strict shortage.
            return mate, owner, [u for u in range(n) if depth[u] != inf]

        cursor = [0] * n
        for root in roots:
            path = [root]
            while path:
                u = path[-1]
                if cursor[u] == len(rows[u]):
                    depth[u] = inf
                    path.pop()
                    continue
                r = rows[u][cursor[u]]
                cursor[u] += 1
                v = owner[r]
                if v < 0 and depth[u] == end:
                    # The previous mate of each child is the edge from
                    # its parent. Flip in reverse, retiring this path.
                    for p in reversed(path):
                        owner[r] = p
                        mate[p], r = r, mate[p]
                        depth[p] = inf
                    break
                if v >= 0 and depth[u] < end and depth[v] == depth[u] + 1:
                    path.append(v)


def _components(graph, reverse):
    """Iterative finishing order followed by reverse flood fills."""
    n = len(graph)
    seen = bytearray(n)
    order = []
    for start in range(n):
        if seen[start]:
            continue
        stack = [(start, iter(graph[start]))]
        seen[start] = 1
        while stack:
            u, edges = stack[-1]
            v = next(edges, None)
            if v is None:
                order.append(u)
                stack.pop()
            elif not seen[v]:
                seen[v] = 1
                stack.append((v, iter(graph[v])))

    component = [-1] * n
    for start in reversed(order):
        if component[start] >= 0:
            continue
        component[start] = start
        todo = [start]
        while todo:
            u = todo.pop()
            for v in reverse[u]:
                if component[v] < 0:
                    component[v] = start
                    todo.append(v)
    return component


def _alternatives(rows, owner):
    # Arc u -> v means that u could take the return now held by v.
    graph = [[] for _ in rows]
    reverse = [[] for _ in rows]
    spare = bytearray(len(rows))
    for u, row in enumerate(rows):
        for r in row:
            v = owner[r]
            if v < 0:
                spare[u] = 1
            elif u != v:
                graph[u].append(v)
                reverse[v].append(u)

    # A displaced holder can finish a chain at any unused return.
    todo = [u for u in range(len(rows)) if spare[u]]
    while todo:
        for v in reverse[todo.pop()]:
            if not spare[v]:
                spare[v] = 1
                todo.append(v)
    return _components(graph, reverse), spare


def support(options: dict[str, list[str]]) -> dict:
    """Find one injection, every individually feasible edge, or a shortage.

    Take and return IDs occupy different namespaces. Each take needs one
    return. Unused returns are allowed. Possible edges need not be jointly
    feasible. Invalid shapes, IDs and repeated candidates raise ValueError.

    >>> support({"b": ["y"], "a": ["y", "x"]})
    {'one': {'a': 'x', 'b': 'y'}, 'possible': {'a': ['x'], 'b': ['y']}, 'shortage': []}
    >>> support({"a": ["x"], "b": ["x"]})
    {'one': None, 'possible': {'a': [], 'b': []}, 'shortage': ['a', 'b']}
    >>> support({})
    {'one': {}, 'possible': {}, 'shortage': []}
    """
    takes, returns, rows = _index(options)
    mate, owner, shortage = _match(rows, len(returns))
    if shortage:
        return {"one": None, "possible": {k: [] for k in takes},
                "shortage": [takes[u] for u in shortage]}

    component, spare = _alternatives(rows, owner)
    one, possible = {}, {}
    for u, key in enumerate(takes):
        one[key] = returns[mate[u]]
        # Free, on a chain to a spare, or on a cycle (including itself).
        possible[key] = [returns[r] for r in rows[u]
                         if owner[r] < 0 or spare[owner[r]] or component[u] == component[owner[r]]]
    return {"one": one, "possible": possible, "shortage": []}
