"""Synchronize whole sets of locally reachable arrangements on physical contacts."""
from collections import Counter, deque
from functools import cache
from itertools import combinations, combinations_with_replacement, product
from first import explore, moves, service, winding, write

work = Counter()


def count(key, n=1):
    work[key] += n
    if sum(work.values()) > 10_000_000:
        raise RuntimeError(work)


def parse():
    rows = []
    with open('first.txt') as f:
        next(f)
        for row in f:
            n, t, x, _, _, spin, *_ = row.split()
            rows.append((int(n), int(t[::-1].translate(str.maketrans('-+', '01')), 2),
                         int(x[::-1], 2), int(spin)))
    return rows


def refine(machine, readiness):
    """Coarsest partition with identical continuation language and chosen outputs."""
    colors = [0] * len(machine)
    while True:
        pal = {}
        new = []
        for options, plus, minus in machine:
            key = (options if readiness else 0,
                   colors[plus] if plus >= 0 else -1,
                   colors[minus] if minus >= 0 else -1)
            new.append(pal.setdefault(key, len(pal)))
        if new == colors:
            return new
        colors = new


def contract(machine, colors):
    quotient = {}
    for i, (r, p, m) in enumerate(machine):
        item = r, colors[p] if p >= 0 else -1, colors[m] if m >= 0 else -1
        assert quotient.setdefault(colors[i], item) == item
    return tuple(quotient.values())


def observer(row):
    n, t, x, _ = row

    @cache
    def internal(y):
        count('internal')
        return {z for z, _, _ in moves(n, t, y)}

    def closure(roots):
        seen = set(roots)
        todo = list(seen)
        while todo:
            u = todo.pop()
            for v in internal(u):
                if v not in seen:
                    seen.add(v)
                    todo.append(v)
        return frozenset(seen)

    @cache
    def ready(y):
        options = 0
        for z in closure([y]):
            options |= {0: 1, 3: 2}.get(z & 3, 0)
        return options

    states = [closure([x + 1])]
    ids = {states[0]: 0}
    words, net, machine = ['+'], [1], []
    for i, group in enumerate(states):
        count('deterministic')
        assert {y.bit_count() - x.bit_count() for y in group} == {net[i]}
        row = [sum(1 << r for r in {ready(y) for y in group})]
        for bit, marker, delta in ((0, '+', 1), (3, '-', -1)):
            after = closure([y ^ 1 for y in group if y & 3 == bit])
            if not after:
                row.append(-1)
                continue
            if after not in ids:
                ids[after] = len(states)
                states.append(after)
                words.append(words[i] + marker)
                net.append(net[i] + delta)
            row.append(ids[after])
        machine.append(tuple(row))

    plain, full = [refine(machine, test) for test in (False, True)]
    tests = []
    for colors in (list(range(len(machine))), plain, full):
        pair = next(((i, j) for i, j in combinations(range(len(machine)), 2)
                     if net[i] == net[j] and colors[i] != colors[j]), None)
        tests.append('.' if pair is None else ','.join(words[i] for i in pair))
    answer = contract(machine, full)
    internal.cache_clear()
    ready.cache_clear()
    return answer, (len(states), len(set(net)), len(set(plain)), *tests)


def clash(r, s):
    return any(not (i & j) for i in range(4) if r & (1 << i)
               for j in range(4) if s & (1 << j))


def synchronous(a, b):
    children = {}
    queue = deque([(0, 0)])
    strong = True
    while queue:
        node = queue.popleft()
        if node in children:
            continue
        count('synchronized')
        left, right = a[node[0]], b[node[1]]
        if clash(left[0], right[0]):
            strong = False
        children[node] = tuple((i, j) for i, j in zip(left[1:], right[1:])
                               if min(i, j) >= 0)
        queue.extend(children[node])

    # Delete nodes with no infinite continuation.
    live = set(children)
    while True:
        keep = {u for u in live if any(v in live for v in children[u])}
        if live == keep:
            break
        live = keep
    weak = bool(live)
    assert weak or not strong

    def advance(node, column):
        i, j = node
        k, h = a[i][column], b[j][column]
        return None if min(k, h) < 0 else (k, h)

    # Includes the initial receipt, then zero or more additional receipts.
    start = (0, 0)
    seen = set()
    depth = 1
    while start is not None and start not in seen:
        seen.add(start)
        u, visited = start, set()
        while u is not None and u not in visited:
            visited.add(u)
            u = advance(u, 2)
            if u is not None:
                u = advance(u, 1)
        if u is not None:
            assert weak
            return weak, strong, depth
        start = advance(start, 1)
        depth += 1
    return weak, strong, 0


def direct(a, b):
    n, t, x, _ = a
    m, s, y, _ = b
    t ^= (1 << n) - 1
    x ^= (1 << n) - 1

    def edges(node):
        l, r = node
        for v, q, _ in moves(n, t, l):
            yield (v, r), q, False
        for v, q, _ in moves(m, s, r):
            yield (l, v), q, False
        if (l & 3, r & 3) in ((3, 0), (0, 3)):
            yield (l ^ 1, r ^ 1), 0, True

    game = explore((x ^ 1, y ^ 1), edges)
    left = explore(x ^ 1, lambda u: moves(n, t, u))
    right = explore(y ^ 1, lambda u: moves(m, s, u))
    count('direct', len(game) + len(left) + len(right))
    _, weak, strong = service(game)
    return len(game), winding(left) and winding(right), weak, strong


def main():
    rows, types, ids = parse(), [], {}
    groups = Counter()
    with open('history.txt', 'x') as f:
        write(f, 'id type subsets levels languages rawDifferent languageDifferent outputDifferent')
        for i, row in enumerate(rows, 1):
            graph, details = observer(row)
            h = ids.setdefault(graph, len(ids) + 1)
            types.append(h)
            groups[row[0], row[-1], h] += 1
            write(f, i, h, *details)
    print('types', len(ids), 'groups', len(groups), work)
    machines = {h: g for g, h in ids.items()}
    with open('machines.txt', 'x') as f:
        write(f, 'type options,plus,minus')
        for i, machine in machines.items():
            write(f, i, *(','.join(map(str, step)) for step in machine))

    links = {}
    with open('joint.txt', 'x') as f:
        write(f, 'type1 type2 weak strong firstDepth')
        for a, b in combinations_with_replacement(machines, 2):
            flags = synchronous(machines[a], machines[b])
            links[a, b] = links[b, a] = flags
            write(f, a, b, *flags)

    totals = {}
    for (n, s, a), (m, r, b) in product(groups, repeat=2):
        weight = groups[n, s, a] * groups[m, r, b]
        spin = s and r
        weak, strong, depth = links[a, b]
        fields = (1, spin, weak, strong, spin and weak, spin and strong,
                  weak and depth == 0, depth == 1)
        acc = totals.setdefault((n, m), [0] * len(fields))
        for i, value in enumerate(fields):
            acc[i] += weight * value
    with open('totals.txt', 'x') as f:
        write(f, 'n m frozen spin weak strong spinWeak spinStrong noTail immediateTail')
        for key in sorted(totals):
            write(f, *key, *totals[key])
    print('ordered totals', list(map(sum, zip(*totals.values()))), work)
    small = [i for i, row in enumerate(rows) if row[0] <= 5]
    with open('direct.txt', 'x') as f:
        write(f, 'left right reachable spin weak strong')
        for i, j in product(small, repeat=2):
            size, *flags = direct(rows[i], rows[j])
            write(f, i + 1, j + 1, size, *flags)
            expected = [rows[i][-1] and rows[j][-1], *links[types[i], types[j]][:2]]
            assert flags == expected, (i+1, j+1, flags, expected)
    print('direct rows', len(small)**2, work, sum(work.values()))


if __name__ == '__main__':
    main()
