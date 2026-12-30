"""Four buffers, their reachable loads, and conditional recovery bounds."""

from collections import deque
from itertools import combinations, product

CODES = range(4)
EMPTY = (0, 0, 0, 0)
LAYOUTS = tuple(product((1, 2, 3), repeat=4))


def text(items):
    return "".join(map(str, items)) or "-"


def csv(rows):
    return "".join(",".join(map(str, row)) + "\n" for row in rows)


def change(y):
    return (y >> 1) - (y & 1)


def step(c, x, u):
    f = [int(bool(u & 2) and x[0] < c[0])]
    f.extend(int(x[j] > 0 and x[j + 1] < c[j + 1]) for j in range(3))
    f.append(int(bool(u & 1) and x[3] > 0))
    z = tuple(x[i] + f[i] - f[i + 1] for i in range(4))
    y = f[0] * 2 + f[-1]
    assert all(0 <= n <= limit for n, limit in zip(z, c))
    assert sum(z) == sum(x) + change(y)
    return y, z


def walk(table, x, word):
    log = []
    for u in word:
        y, x = table[x][u]
        log.append(y)
    return x, tuple(log)


def pair(a, b):
    return (a, b) if a <= b else (b, a)


class Line:
    def __init__(self, layout):
        self.c = layout
        self.prefix = {EMPTY: ()}
        work = deque([EMPTY])
        self.table = {}
        while work:
            x = work.popleft()
            self.table[x] = tuple(step(layout, x, u) for u in CODES)
            for u, (y, z) in enumerate(self.table[x]):
                if z not in self.prefix:
                    self.prefix[z] = self.prefix[x] + (u,)
                    work.append(z)
        self.states = sorted(self.table)
        # Label a class by its smallest member. Record every finite horizon.
        self.levels = [{x: EMPTY for x in self.states}]
        while True:
            prior = self.levels[-1]
            labels = {}
            after = {}
            for x in self.states:
                signature = tuple((y, prior[z]) for y, z in self.table[x])
                after[x] = labels.setdefault(signature, x)
            if prior == after:
                break
            self.levels.append(after)
        self.kind = self.levels[-1]

    def separator(self, a, b):
        if self.kind[a] == self.kind[b]:
            return ()
        word = []
        depth = next(i for i, level in enumerate(self.levels) if level[a] != level[b])
        for index in range(depth - 1, -1, -1):
            labels = self.levels[index]
            for u in CODES:
                y, after_a = self.table[a][u]
                z, after_b = self.table[b][u]
                if y != z or labels[after_a] != labels[after_b]:
                    word.append(u)
                    a, b = after_a, after_b
                    break
        return tuple(word)

    def common(self, v):
        a, b = v
        for u in CODES:
            y, after_a = self.table[a][u]
            z, after_b = self.table[b][u]
            if y == z and self.kind[after_a] != self.kind[after_b]:
                yield u, pair(after_a, after_b)

    def graph(self, equal_stock=False):
        return {v: tuple(self.common(v)) for v in combinations(self.states, 2)
                if self.kind[v[0]] != self.kind[v[1]]
                and (not equal_stock or sum(v[0]) == sum(v[1]))}


def ranks(graph):
    # Rank one means every next request merges or separates the candidates.
    # A nonempty fixed point can be followed forever.
    current = set(graph)
    answer = {}
    depth = 1
    while current:
        keep = {v for v in current if any(w in current for u, w in graph[v])}
        if keep == current:
            answer.update(dict.fromkeys(current, -1))
            break
        answer.update(dict.fromkeys(current - keep, depth))
        depth += 1
        current = keep
    return answer


def delay(rank, actual, options):
    waits = [rank.get(pair(actual, other), 0) for other in options]
    return -1 if -1 in waits else max(waits)


def common_word(line, rank, a, b):
    # Report an oriented cycle even if the pair graph interchanges the endpoints.
    seen, word = {}, []
    while (a, b) not in seen:
        seen[a, b] = len(word)
        value = rank[pair(a, b)]
        if value == 1:
            return tuple(word), (), a, b
        need = value if value < 0 else value - 1
        u = next(u for u, dest in line.common((a, b)) if rank[dest] == need)
        word.append(u)
        a, b = line.table[a][u][1], line.table[b][u][1]
    start = seen[a, b]
    return tuple(word[:start]), tuple(word[start:]), a, b
