"""Enumerate frozen receivers, then check the ordered four-site products."""
from collections import deque
from itertools import product


def bits(n, x, alphabet='01'):
    return ''.join(alphabet[(x >> i) & 1] for i in range(n))


def moves(n, t, x):
    for i in range(n):
        j = (i + 1) % n
        p, q = (x >> i) & 1, (x >> j) & 1
        if p == q:
            continue
        y = x ^ (1 << i) ^ (1 << j)
        flow = (p - q) if i == 0 else 0
        if ((t >> i) & 1) == p:
            yield y, flow, False
        if (x >> ((i - 1) % n) & 1) == p and (x >> ((j + 1) % n) & 1) == q:
            yield y, flow, False


def links(n, t, k, x):
    yield from moves(n, t, x)
    high = x.bit_count() - k
    assert high in (0, 1)
    if x & 3 == 3 * high:
        yield x ^ 1, 0, True


def explore(root, expand):
    graph = {}
    frontier = deque([root])
    while frontier:
        u = frontier.popleft()
        if u in graph:
            continue
        graph[u] = list(expand(u))
        frontier.extend(v for v, _, _ in graph[u] if v not in graph)
    return graph


def components(graph):
    """Tarjan, for the small graphs in this table."""
    index, low, active, stack, answer = {}, {}, set(), [], []

    def visit(u):
        index[u] = low[u] = len(index)
        stack.append(u)
        active.add(u)
        for v, _, _ in graph[u]:
            if v not in index:
                visit(v)
                low[u] = min(low[u], low[v])
            elif v in active:
                low[u] = min(low[u], index[v])
        if low[u] == index[u]:
            part = set()
            while u not in part:
                v = stack.pop()
                active.remove(v)
                part.add(v)
            answer.append(part)

    for u in graph:
        if u not in index:
            visit(u)
    return answer


def winding(graph):
    for part in components(graph):
        root = next(iter(part))
        potential = {root: 0}
        todo = [root]
        while todo:
            u = todo.pop()
            for v, q, _ in graph[u]:
                if v not in part:
                    continue
                value = potential[u] + q
                if v in potential:
                    if potential[v] != value:
                        return True
                else:
                    potential[v] = value
                    todo.append(v)
    return False


def service(graph):
    back = {u: [] for u in graph}
    can = set()
    for u, edges in graph.items():
        for v, _, bridge in edges:
            if bridge:
                can.add(u)
            else:
                back[v].append(u)
    some = bool(can)
    todo = list(can)
    while todo:
        u = todo.pop()
        for v in back[u]:
            if v not in can:
                can.add(v)
                todo.append(v)
    weak = any(event and v in part for part in components(graph)
               for u in part for v, _, event in graph[u])
    strong = len(can) == len(graph)
    assert some >= weak >= strong
    return some, weak, strong


def classify(n, t, x):
    iso = explore(x + 1, lambda u: moves(n, t, u))
    both = explore(x + 1, lambda u: links(n, t, x.bit_count(), u))
    return len(iso), len(both), winding(iso), *service(both)


def actual(n, a, b):
    """Run the physical left and right, without normalized handshake states."""
    mask = (1 << n) - 1
    t, x = a
    t, x = t ^ mask, x ^ mask
    s, y = b

    def step(pair):
        l, r = pair
        for v, q, _ in moves(n, t, l):
            yield (v, r), q, False
        for v, q, _ in moves(n, s, r):
            yield (l, v), q, False
        if (l & 3, r & 3) in ((3, 0), (0, 3)):
            yield (l ^ 1, r ^ 1), 0, True

    start = (x ^ 1, y ^ 1)
    assert list(step((x, y))) == [(start, 0, True)]
    graph = explore(start, step)
    left = explore(start[0], lambda u: moves(n, t, u))
    right = explore(start[1], lambda u: moves(n, s, u))
    opposite = any((l & 3, r & 3) == (0, 3) for l, r in graph)
    repeat = any((l & 3, r & 3) == (3, 0) for l, r in graph)
    return len(graph), winding(left) and winding(right), *service(graph), opposite, repeat


def write(f, *vals):
    print(*(int(x) if isinstance(x, bool) else x for x in vals), file=f)


def main():
    four = {}
    with open('first.txt', 'x') as out:
        write(out, 'n signs initial isolated reachable spin back weak strong')
        for n in range(4, 10):
            total = [0] * 8
            for t in range(1, (1 << n) - 1):
                for x in range(0, 1 << n, 4):
                    if any(moves(n, t, x)):
                        continue
                    a, b, spin, back, weak, strong = classify(n, t, x)
                    write(out, n, bits(n, t, '-+'), bits(n, x),
                          a, b, spin, back, weak, strong)
                    if n == 4:
                        four[t, x] = spin, back, weak, strong
                    for i, flag in enumerate((1, spin, back, weak, strong,
                                              spin and weak, spin and strong, a+b)):
                        total[i] += flag
            print(n, total)
    visited = 0
    differences = [0] * 4
    with open('pairs.txt', 'x') as out:
        write(out, 'left right reachable spin any weak strong opposite forward altSpin altBack altWeak altStrong')
        for (i, a), (j, b) in product(enumerate(four, 1), repeat=2):
            size, *flags, opposite, forward = actual(4, a, b)
            expected = [u and v for u, v in zip(four[a], four[b])]
            write(out, i, j, size, *flags, opposite, forward, *expected)
            # The first run asserted equality here. Pair (1, 1) refuted it.
            for k in range(4):
                differences[k] += flags[k] != expected[k]
            visited += size
    print('differences', differences)
    print('ordered products', len(four)**2, 'reachable states', visited)


if __name__ == '__main__':
    main()
