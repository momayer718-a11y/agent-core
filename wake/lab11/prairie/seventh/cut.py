"""Disable one physical ring edge at every reachable state of each short game."""
from collections import Counter
from itertools import product
from functools import cache
from first import components, explore, moves, write
from contact import parse


def full(a, b):
    _, t, x, _ = a
    _, s, y, _ = b
    t ^= 15
    x ^= 15
    edge = {(1 << i) ^ (1 << ((i+1) % 4)): i for i in range(4)}

    def expand(node):
        u, v = divmod(node, 16)
        for z, _, _ in moves(4, t, u):
            yield 16*z + v, edge[u ^ z], False
        for z, _, _ in moves(4, s, v):
            yield 16*u + z, 4 + edge[v ^ z], False
        if (u & 3, v & 3) in ((0, 3), (3, 0)):
            yield node ^ 17, 8, True

    return explore((16*x+y) ^ 17, expand), (t, s)


def maxima(graph, stop):
    g = {u: [e for e in edges if e[1] != stop] for u, edges in graph.items()}
    parts = components(g)
    group = {v: i for i, p in enumerate(parts) for v in p}

    @cache
    def value(i):
        best = 0
        for u in parts[i]:
            for v, _, hit in g[u]:
                j = group[v]
                if i == j:
                    if hit:
                        return float('inf')
                else:
                    best = max(best, hit + value(j))
        return best

    result = {u: value(group[u]) for u in graph}
    value.cache_clear()
    return result


def bound(x, t, e):
    if e == 0 or (t >> 1 & 1) != (t >> 3 & 1):
        return None
    cells = [x >> i & 1 for i in range(4)]
    if t >> 1 & 1 == 0:
        cells = [cells[i] for i in (1, 0, 3, 2)]
        e = 4-e
    return (cells[0] == cells[1]) + cells[2:e+1].count(0) + sum(cells[e+1:])


def main():
    rows = [r for r in parse() if r[0] == 4]
    frequency, limited = Counter(), Counter()
    total = 0
    with open('cut.txt', 'x') as f:
        write(f, 'i j vertices L0 L1 L2 L3 R0 R1 R2 R3')
        for i, j in product(range(len(rows)), repeat=2):
            graph, terrain = full(rows[i], rows[j])
            total += 9 * len(graph)
            states = sorted(graph)
            cols = []
            for e in range(8):
                side = e // 4
                result = maxima(graph, e)
                for state in states:
                    maximum = result[state]
                    frequency[maximum] += 1
                    cap = bound(divmod(state, 16)[side], terrain[side], e % 4)
                    if cap is not None:
                        assert maximum <= cap
                        limited[maximum] += 1
                    assert maximum < 10, (i, j, state, e, maximum)
                cols.append(''.join(str(result[v]) for v in states))
            write(f, i + 1, j + 1, ','.join(map(str, states)), *cols)
    print('positions', total, 'remaining', frequency, 'specific bound', limited)


if __name__ == '__main__':
    main()
