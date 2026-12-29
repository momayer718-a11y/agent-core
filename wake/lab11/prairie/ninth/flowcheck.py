"""Verify arbitrary-input claims by closed walks through a chosen root."""
from itertools import product


def groups(arcs):
    # Iterative Tarjan search, sink components first.
    visit = {}
    low = {}
    active = set()
    opened = []
    for source in arcs:
        if source in visit:
            continue
        path = [(source, 0)]
        while path:
            u, i = path[-1]
            if i == 0:
                visit[u] = low[u] = len(visit)
                opened.append(u)
                active.add(u)
            if i < len(arcs[u]):
                v, weight = arcs[u][i]
                path[-1] = u, i + 1
                if v not in visit:
                    path.append((v, 0))
                elif v in active:
                    low[u] = min(low[u], visit[v])
                continue
            path.pop()
            if path:
                parent = path[-1][0]
                low[parent] = min(low[parent], low[u])
            if low[u] == visit[u]:
                block = set()
                while u not in block:
                    v = opened.pop()
                    active.remove(v)
                    block.add(v)
                yield u, block
    assert not active


def paths(source, block, edges):
    # Store both signed and absolute sums on a breadth-first path tree.
    result = {source: (0, 0)}
    queue = [source]
    for u in queue:
        a, b = result[u]
        for v, w in edges[u]:
            if v in block and v not in result:
                result[v] = a + w, b + abs(w)
                queue.append(v)
    assert len(result) == len(block)
    return result


def audit(table, states):
    starts = sorted(product(*states))
    nodes = starts[:]
    arcs = {}
    back = {v: [] for v in starts}
    for u in nodes:
        x, y = u
        arcs[u] = []
        for side in range(2):
            a, i = table[x][side]
            b, j = table[y][side]
            v = a, b
            if v not in back:
                nodes.append(v)
                back[v] = []
            arcs[u].append((v, j - i))
            back[v].append((u, j - i))
    flags = {}
    for root, block in groups(arcs):
        there = paths(root, block, arcs)
        home = paths(root, block, back)
        mark = 0
        for u in block:
            a, b = there[u]
            # Test both root-to-u-to-root and root-to-u-edge-v-to-root.
            # If all their sums vanish, each internal edge weight equals
            # there[v] - there[u], so every closed walk has zero weight.
            for v, w in arcs[u] + [(u, 0)]:
                if v not in block:
                    mark |= flags[v]
                else:
                    c, d = home[v]
                    if b + abs(w) + d:
                        mark |= 1
                    if a + w + c:
                        mark |= 2
        for u in block:
            flags[u] = mark
    cells = [str(len(starts))]
    for bit in (1, 2):
        missing = [p for p in starts if not flags[p] & bit]
        cells.extend([str(len(missing)), ','.join(map(str, missing[0])) if missing else '-'])
    return cells
