"""Direct bead dynamics and exact tests on pairs of terminal bit strings."""
from collections import Counter, deque
from itertools import product

WORDS = [('AABABB', 'ABAABB'), ('AAABBB', 'BBBAAA')]


def send(rule, n, state, d):
    # Least significant bit is on the right.
    pos = 0 if d else n - 1
    visited = set()
    while 0 <= pos < n:
        item = state, pos, d
        if item in visited:
            return None
        visited.add(item)
        old = (state >> pos) & 1
        code = rule[2 * old + d]
        state ^= (old ^ (code >> 1)) << pos
        d = code & 1
        pos += 1 if d else -1
    return state, int(pos < 0)


def machine(rule, n):
    return [[send(rule, n, x, d) for d in (0, 1)] for x in range(1 << n)]


def drive(table, x, word):
    out = ''
    for c in word:
        x, side = table[x][int(c == 'B')]
        out += 'AB'[side]
    return x, out


def pairs(table, words):
    return [tuple(drive(table, x, w)[0] for w in words) for x in range(len(table))]


def backwards(seeds, rev):
    distance = dict.fromkeys(seeds, 1)
    queue = deque(distance)
    while queue:
        u = queue.popleft()
        for v in rev[u]:
            if v not in distance:
                distance[v] = distance[u] + 1
                queue.append(v)
    return distance


def analyse(table, starts):
    # Ordered pairs. Retain even the diagonal, which can never emit a difference.
    rev = {v: [] for v in starts}
    todo = list(rev)
    edges = {}
    different = []
    for a, b in todo:
        v = (a, b)
        edges[v] = []
        for (x, i), (y, j) in zip(table[a], table[b]):
            w = (x, y)
            if w not in rev:
                rev[w] = []
                todo.append(w)
            rev[w].append(v)
            edges[v].append(w)
            if i != j:
                different.append((v, w))
    dist = backwards((v for v, w in different), rev)

    # Kosaraju, iterative, on the reachable ordered pairs only.
    done = set()
    order = []
    for v in todo:
        if v in done:
            continue
        stack = [(v, False)]
        while stack:
            u, end = stack.pop()
            if end:
                order.append(u)
            elif u not in done:
                done.add(u)
                stack.append((u, True))
                stack.extend((w, False) for w in edges[u])
    component = {}
    for v in reversed(order):
        if v in component:
            continue
        queue = [v]
        component[v] = v
        for u in queue:
            for w in rev[u]:
                if w not in component:
                    component[w] = v
                    queue.append(w)
    repeat = backwards((v for v, w in different if component[v] == component[w]), rev)
    assert repeat.keys() <= dist.keys()
    return dist, repeat


def describe(rule):
    return ''.join(map(str, rule))


def group(data, dist, repeat):
    changed = sum(a != b for a, b in data)
    hist = Counter(dist[v] for v in data if v in dist)
    read = sum(hist.values())
    forever = sum(v in repeat for v in data)
    return [changed, hist[1], read, changed - read, forever,
            ','.join(str(hist[i]) for i in range(1, max(hist, default=0) + 1)) or '-']


def main():
    print('rule n ignores_input bijection loops starts '
          '[changed one readable blind permanent shortest_histogram]*2')
    first = {}
    for rule in product(range(4), repeat=4):
        name = describe(rule)
        ignores = int(rule[0] == rule[1] and rule[2] == rule[3])
        bijection = int(len(set(rule)) == 4)
        for n in range(1, 9):
            table = machine(rule, n)
            loops = sum(row.count(None) for row in table)
            row = [name, n, ignores, bijection, loops]
            if loops:
                print(*row, 0)
                continue
            data = [pairs(table, words) for words in WORDS]
            dist, repeat = analyse(table, data[0] + data[1])
            print(*row, len(table), *group(data[0], dist, repeat),
                  *group(data[1], dist, repeat))
            for k, starts in enumerate(data):
                for x, v in enumerate(starts):
                    if v[0] == v[1]:
                        continue
                    depth = dist.get(v, 0)
                    for label, present in [('changed', True), ('one', depth == 1),
                                           ('delay', depth > 1), ('blind', not depth),
                                           ('finite', depth and v not in repeat),
                                           ('permanent', v in repeat)]:
                        if present:
                            first.setdefault((k, n, label), (name, x, *v, depth))
        print(end='', flush=True)
    for key, value in sorted(first.items()):
        print('first', *key, *value)


if __name__ == '__main__':
    main()
