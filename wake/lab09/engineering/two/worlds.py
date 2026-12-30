"""The synthetic sites. A route emits one mark at every traversed edge."""

from itertools import combinations, permutations


def layout(n):
    if n == 4:
        return ((0, 1), (1, 2), (2, 3)), ((3, 0), (0, 2), (3, 1))
    if n == 5:
        return ((2, 4), (1, 3), (0, 2), (1, 2)), ((4, 0), (3, 2), (1, 4),
                                                    (3, 0), (0, 1), (4, 3))
    raise ValueError("unsupported size")


def omissions(n):
    if n == 4:
        for mask in range(512):
            yield mask, "missing_"+str(mask.bit_count())
    elif n == 5:
        yield 0, "intact"
        for row in range(4):
            yield 15 << (4*row), "one_job"
        for col in range(4):
            yield 4369 << col, "one_source"
        for order in permutations(range(4)):
            yield sum(1 << (i*4+j) for i, j in enumerate(order)), "scattered"
    else:
        raise ValueError("unsupported size")


def environments(n):
    for edges in combinations(combinations(range(n), 2), n-1):
        nodes = {0}
        for _ in range(n-1):
            for a, b in edges:
                if a in nodes or b in nodes:
                    nodes.update((a, b))
        if len(nodes) == n:
            yield from permutations(edges)


def marks(wiring, jobs):
    adjacency = [[] for _ in range(len(wiring)+1)]
    for edge, (a, b) in enumerate(wiring):
        adjacency[a].append((b, edge))
        adjacency[b].append((a, edge))
    words = []
    for a, b in jobs:
        paths = {a: 0}
        queue = [a]
        for i in queue:
            for j, edge in adjacency[i]:
                if j not in paths:
                    paths[j] = paths[i] | (1 << edge)
                    queue.append(j)
        words.append(paths[b])
    return tuple(words)


def ordinary(n, jobs):
    events = []
    for wiring in environments(n):
        history = sum(value << ((n-1)*k) for k, value in enumerate(marks(wiring, jobs)))
        events.append((wiring, history))
    return events


def changed(path, s):
    return ((path << 1) & ((1 << s)-1)) | (path >> (s-1))
