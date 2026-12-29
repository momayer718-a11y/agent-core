"""Two forward cursors. Search fair interleavings, paired rounds and single swaps."""
from collections import Counter
from itertools import product
from contact import parse
from first import write

budget = Counter()


def assignments():
    with open('checked.txt') as f:
        next(f)
        primary = [i for i, r in enumerate(f, 1) if int(r.split()[0]) <= 6
                   and r.split()[3:5] == ['1', '1']]
    with open('direct.txt') as f:
        next(f)
        secondary = [(i, j) for i, j, _, _, w, _ in (map(int, r.split()) for r in f)
                     if w and not (i in primary and j in primary)]
    assert len(primary) == 18 and len(secondary) == 238
    return [('M', i, j) for i, j in product(primary, repeat=2)] + [
        ('E', i, j) for i, j in secondary]


class Schedule:
    def __init__(self, left, right):
        n, t, x, _ = left
        m, s, y, _ = right
        self.n, self.m, self.N = n, m, n+m
        self.initial = x ^ ((1 << n)-1) | (y << n)
        self.at, self.bt = [], []
        for size, grades, offset in ((n, t ^ ((1 << n)-1), 0), (m, s, n)):
            for i in range(size):
                a, b, c, d = [1 << (offset + j % size) for j in range(i-1, i+3)]
                self.at.append((b+c, b if grades >> i & 1 else c))
                self.bt.append((a+b+c+d, a+b, c+d, b+c))
        self.bt.append((3+(3 << n), 3, 3 << n, 1+(1 << n)))

    def a(self, x, i):
        mask, pattern = self.at[i]
        return x ^ mask if x & mask == pattern else x

    def b(self, x, j):
        mask, full, empty, change = self.bt[j]
        return x ^ change if x & mask in (full, empty) else x

    def graph(self, paired):
        N = self.N
        states = [(self.initial, i, 0) for i in range(N)]
        ids = {v: i for i, v in enumerate(states)}
        edges = []
        for x, i, j in states:
            u, v = self.a(x, i), self.b(x, j)
            k, h = (i+1) % N, (j+1) % (N+1)
            if paired:
                z, w = self.b(u, j), self.a(v, i)
                choices = ((z, k, h), (w, k, h))
                hits = int(j == N and u != z) + 2 * (j == N and x != v)
            else:
                choices = ((u, k, j), (v, i, h))
                hits = 2 * (j == N and x != v)
            ends = []
            for target in choices:
                if target not in ids:
                    ids[target] = len(states)
                    states.append(target)
                ends.append(ids[target])
            edges.append((ends[0], ends[1], hits))
        budget['round' if paired else 'free'] += len(states)
        if sum(budget.values()) > 32_000_000:
            raise RuntimeError(budget)
        return states, edges

    def flow(self, state):
        x, i, j = state
        y = self.a(x, i)
        z = self.b(y, j)
        return tuple((int(x >> h & 1)*2-1 if i == h and x != y else 0)
                     + (int(y >> h & 1)*2-1 if j == h and y != z else 0)
                     for h in (0, self.n))


def partition(edges, ignore_hits):
    """Kosaraju with an optional deletion of successful contacts."""
    n = len(edges)
    after = [[] for _ in range(n)]
    before = [[] for _ in range(n)]
    for u, (a, b, hits) in enumerate(edges):
        for tag, v in ((1, a), (2, b)):
            if not (ignore_hits and hits & tag):
                after[u].append(v)
                before[v].append(u)
    seen = bytearray(n)
    order = []
    for u in range(n):
        if seen[u]:
            continue
        todo = [u]
        while todo:
            v = todo.pop()
            if v < 0:
                order.append(~v)
            elif not seen[v]:
                seen[v] = 1
                todo.append(~v)
                todo.extend(after[v])
    ids, size = [-1]*n, 0
    for v in reversed(order):
        if ids[v] >= 0:
            continue
        todo = [v]
        while todo:
            u = todo.pop()
            if ids[u] >= 0:
                continue
            ids[u] = size
            todo.extend(before[u])
        size += 1
    return ids, size


def properties(edges, paired, N):
    # Full components form a DAG numbered from sources to sinks.
    component, n = partition(edges, False)
    clean, k = partition(edges, True)
    inside, repeat, avoid = [0]*n, [False]*n, [0]*k
    children = [set() for _ in range(n)]
    for u, (a, b, hits) in enumerate(edges):
        i = component[u]
        for tag, v in ((1, a), (2, b)):
            if component[v] == i:
                inside[i] |= tag
                if hits & tag:
                    repeat[i] = True
            else:
                assert component[v] > i
                children[i].add(component[v])
            if not hits & tag and clean[u] == clean[v]:
                avoid[clean[u]] |= tag
    fair = (lambda z: z > 0) if paired else (lambda z: z == 3)
    weak = [repeat[i] and fair(inside[i]) for i in range(n)]
    strong = [repeat[i] or bool(children[i]) for i in range(n)]
    must = [True]*n
    for u in range(len(edges)):
        if fair(avoid[clean[u]]):
            must[component[u]] = False
    for i in reversed(range(n)):
        for j in children[i]:
            weak[i] |= weak[j]
            strong[i] &= strong[j]
            must[i] &= must[j]
    values = [(weak[i], strong[i], must[i]) for i in component[:N]]
    assert all(w >= s >= m for w, s, m in values)
    return values


def free_test(rule):
    states, edges = rule.graph(False)
    results = properties(edges, False, rule.N)
    assert len(set(results)) == 1
    return len(states), results[0]


def orbits(rule, states, edges):
    fate = {}

    def again(u):
        todo = {}
        while u not in fate and u not in todo:
            todo[u] = len(todo)
            u = edges[u][0]
        if u in fate:
            answer = fate[u]
        else:
            answer = any(edges[v][2] & 1 for v in list(todo)[todo[u]:])
        fate.update(dict.fromkeys(todo, answer))
        return answer

    for p in range(rule.N):
        order = {}
        u = p
        while u not in order:
            order[u] = len(order)
            u = edges[u][0]
        path = list(order)
        start = order[u]
        cycle = path[start:]
        count = sum(edges[v][2] & 1 for v in cycle)
        assert count % 2 == 0 and len(cycle) % (rule.N * (rule.N+1)) == 0
        left, right = map(sum, zip(*(rule.flow(states[v]) for v in cycle)))
        if count:
            assert min(abs(left), abs(right)) >= count // 2
        changes = [r for r, v in enumerate(path, 1)
                   if again(edges[v][1]) != bool(count)]
        first = changes[0] if changes else 0
        initial = int(rule.N+1 in changes)
        crossings = sum(r % (rule.N+1) == 0 for r in changes) - initial
        other = len(changes) - initial - crossings
        yield start, len(cycle), count // 2, left, right, first, initial, crossings, other


def main():
    rows = parse()
    with open('scans.txt', 'x') as scans, open('phases.txt', 'x') as phases:
        write(scans, 'set i j N free round freeWeak freeStrong freeMust roundWeak',
              'roundStrong roundMust AB gain loss')
        write(phases, 'i j p weak strong must pre period q left right first initial bridges internal')
        for index, (label, i, j) in enumerate(assignments(), 1):
            rule = Schedule(rows[i-1], rows[j-1])
            total, flags = free_test(rule)
            states, edges = rule.graph(True)
            by_phase = properties(edges, True, rule.N)
            fixed = gain = loss = 0
            for p, data in enumerate(orbits(rule, states, edges)):
                _, _, q, _, _, first, *_ = data
                w, s, m = by_phase[p]
                assert flags[0] >= w >= bool(q) >= m >= flags[2]
                assert not first or (w and not m)
                write(phases, i, j, p, w, s, m, *data)
                fixed += q > 0
                gain += bool(first and not q)
                loss += bool(first and q)
            write(scans, label, i, j, rule.N, total, len(states), *flags,
                  *map(sum, zip(*by_phase)), fixed, gain, loss)
            if index % 50 == 0 or index in (324, 562):
                print(index, budget, flush=True)


if __name__ == '__main__':
    main()
