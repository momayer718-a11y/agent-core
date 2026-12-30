"""Research only. Check *constancy* over binary tables with two exact margins.

Cells are flattened in round-major, station-minor order. A feasible witness
is constructed from the evidence, never from the withheld ground truth.
"""

from collections import deque


def _text(value, length, symbols):
    if type(value) is not str or len(value) != length or not set(value) <= set(symbols):
        raise ValueError("wrong length or alphabet")


def _feasible(rows, cols, seen):
    """Place residual R entries one at a time, rerouting earlier ones as needed."""
    nr, nc = len(rows), len(cols)
    vertices = nr + nc
    demand = rows + cols
    edges = [[] for _ in range(vertices)]
    right = [s == "R" for s in seen]
    for j, state in enumerate(seen):
        u, v = j // nc, nr + j % nc
        if state == "R":
            demand[u] -= 1
            demand[v] -= 1
        elif state == "?":
            edges[u].append((v, j))
            edges[v].append((u, j))
    if any(k < 0 or k > len(edges[i]) for i, k in enumerate(demand)):
        raise ValueError("visible cells contradict a total")
    for root in range(nr):
        for _ in range(demand[root]):
            parent = [None] * vertices
            parent[root] = (-1, -1)
            queue = deque([root])
            while queue:
                u = queue.popleft()
                if u >= nr and demand[u]:
                    break
                for v, j in edges[u]:
                    if parent[v] is None and right[j] == (u >= nr):
                        parent[v] = u, j
                        queue.append(v)
            else:
                raise ValueError("no table meets these totals")
            demand[u] -= 1
            while u != root:
                u, j = parent[u]
                right[j] = not right[j]
    return "".join("R" if v else "L" for v in right)


def _cyclic_edges(tape, seen, nr, nc):
    """Keep edges internal to strongly connected components, without recursion."""
    graph = [[] for _ in range(nr + nc)]
    reverse = [[] for _ in graph]
    for j, visible in enumerate(seen):
        if visible == "?":
            u, v = j // nc, nr + j % nc
            if tape[j] == "R":
                u, v = v, u
            graph[u].append((v, j))
            reverse[v].append(u)
    finished, visited = [], set()
    for start in range(len(graph)):
        stack = [(start, False)]
        while stack:
            u, done = stack.pop()
            if done:
                finished.append(u)
            elif u not in visited:
                visited.add(u)
                stack.append((u, True))
                stack.extend((v, False) for v, _ in graph[u] if v not in visited)
    component = {}
    for start in reversed(finished):
        if start in component:
            continue
        pending = [start]
        component[start] = start
        while pending:
            u = pending.pop()
            for v in reverse[u]:
                if v not in component:
                    component[v] = start
                    pending.append(v)
    return tuple(tuple((v, j) for v, j in out if component[u] == component[v])
                 for u, out in enumerate(graph))


class Ledger:
    """One feasible completion and its exchange graph. All totals count R."""

    def __init__(self, rounds, stations, seen):
        if type(rounds) is not list or type(stations) is not list or not rounds or not stations:
            raise ValueError("nonempty lists required")
        nr, nc = len(rounds), len(stations)
        for line, bound in ((rounds, nc), (stations, nr)):
            if any(type(n) is not int or not 0 <= n <= bound for n in line):
                raise ValueError("invalid total")
        if sum(rounds) != sum(stations):
            raise ValueError("different grand totals")
        _text(seen, nr * nc, "LR?")
        self.tape = _feasible(rounds, stations, seen)
        self.arcs = _cyclic_edges(self.tape, seen, nr, nc)
        self.variable = frozenset(j for arcs in self.arcs for _, j in arcs)

    def first(self, old, order=None):
        """Fixed first loss in issue order. Zero means clean. None means variable."""
        n = len(self.tape)
        _text(old, n, "LR")
        if order is None:
            order = range(1, n+1)
        elif (type(order) is not list or len(order) != n or
              any(type(j) is not int or not 1 <= j <= n for j in order) or len(set(order)) != n):
            raise ValueError("expected a one-based permutation of cell numbers")
        for i, cell in enumerate(order, 1):
            j = cell - 1
            if j in self.variable:
                return None
            if self.tape[j] != old[j]:
                return i
        return 0

    def difference(self, old, hold, control):
        """Fixed difference in saved errors, or None if two values are possible."""
        n = len(self.tape)
        _text(old, n, "LR")
        _text(hold, n, "01")
        _text(control, n, "01")
        if hold.count("1") != control.count("1"):
            raise ValueError("unmatched hold counts")
        delta = [int(x) - int(y) for x, y in zip(hold, control)]
        mismatch = [x != y for x, y in zip(old, self.tape)]
        # Potentials must agree along every path inside a component.
        potential = [None] * len(self.arcs)
        for start in range(len(self.arcs)):
            if potential[start] is not None:
                continue
            potential[start] = 0
            pending = [start]
            while pending:
                u = pending.pop()
                for v, j in self.arcs[u]:
                    step = -delta[j] if mismatch[j] else delta[j]
                    value = potential[u] + step
                    if potential[v] is None:
                        potential[v] = value
                        pending.append(v)
                    elif potential[v] != value:
                        return None
        return sum(d for d, err in zip(delta, mismatch) if err)


def diagnose(rounds, stations, seen, old, hold, control, order=None):
    """One-based variable cell numbers and fixed answers, if forced by evidence."""
    ledger = Ledger(rounds, stations, seen)
    return {"first": ledger.first(old, order), "difference": ledger.difference(old, hold, control),
            "variable": [j+1 for j in range(len(seen)) if j in ledger.variable]}
