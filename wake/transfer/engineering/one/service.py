"""Synthetic four-buffer service and finite future equivalence."""

from itertools import product

LAYOUTS = tuple(product(range(1, 4), repeat=4))
INPUTS = range(4)
EMPTY = (0, 0, 0, 0)


def digits(xs):
    return "".join(map(str, xs))


def csv(rows):
    return "".join(",".join(map(str, r)) + "\n" for r in rows)


def step(c, x, request):
    movement = [int(bool(request & 2) and x[0] < c[0])]
    for k in range(3):
        movement.append(int(x[k] > 0 and x[k + 1] < c[k + 1]))
    movement.append(int(bool(request & 1) and x[3] > 0))
    y = tuple(x[i] + movement[i] - movement[i + 1] for i in range(4))
    assert sum(y) == sum(x) + movement[0] - movement[-1]
    assert all(0 <= n <= b for n, b in zip(y, c))
    return y, 2 * movement[0] + movement[-1]


def partition(values):
    codes = {}
    return tuple(codes.setdefault(v, len(codes)) for v in values)


class Plant:
    """All physical states. No transition table is given to the observer."""

    def __init__(self):
        self.states = [(c, x) for c in LAYOUTS for x in product(*(range(b + 1) for b in c))]
        self.index = {state: i for i, state in enumerate(self.states)}
        self.stock = [sum(x) for c, x in self.states]
        self.start = {c: self.index[c, EMPTY] for c in LAYOUTS}
        self.advance = []
        self.report = []
        for c, x in self.states:
            arcs = [step(c, x, u) for u in INPUTS]
            self.advance.append(tuple(self.index[c, y] for y, r in arcs))
            self.report.append(tuple(r for y, r in arcs))

    def run(self, i, script):
        trace = bytearray()
        for u in script:
            trace.append(self.report[i][u])
            i = self.advance[i][u]
        return i, bytes(trace)

    def reachable(self, c):
        root = self.start[c]
        stack = [root]
        seen = {root}
        while stack:
            for dest in self.advance[stack.pop()]:
                if dest not in seen:
                    stack.append(dest)
                    seen.add(dest)
        return sorted(seen)


class Futures:
    def __init__(self, plant):
        self.p = plant
        self.levels = [(0,) * len(plant.states)]
        while True:
            last = self.levels[-1]
            layer = partition((out, *(last[k] for k in nxt))
                              for out, nxt in zip(plant.report, plant.advance))
            if layer == last:
                break
            self.levels.append(layer)
        self.kind = self.levels[-1]

    def witness(self, i, j):
        """Shortest lexicographic input separating two states, or () if equivalent."""
        if self.kind[i] == self.kind[j]:
            return ()
        depth = next(t for t, level in enumerate(self.levels) if level[i] != level[j])
        p = self.p
        result = []
        for h in range(depth, 0, -1):
            level = self.levels[h - 1]
            for u in INPUTS:
                a, b = p.advance[i][u], p.advance[j][u]
                if p.report[i][u] != p.report[j][u] or level[a] != level[b]:
                    result.append(u)
                    i, j = a, b
                    break
            else:
                raise ArithmeticError("incomplete refinement")
        return tuple(result)
