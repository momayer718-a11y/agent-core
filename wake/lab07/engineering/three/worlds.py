"""Synthetic hosts. Only ordinary completed work leaves usage marks."""

from itertools import combinations, permutations, product
from typing import NamedTuple


class World(NamedTuple):
    queries: tuple[str, ...]
    resources: tuple[str, ...]
    # Each request has two orders, each order a sequence of feasible bundles.
    menu: tuple


def workshop():
    tools = range(4)
    jobs = list(combinations(tools, 2)) + list(combinations(tools, 3))
    menus = []
    for job in jobs:
        pairs = tuple((1 << a) | (1 << b) for a, b in combinations(job, 2))
        menus.append((pairs, pairs[::-1]))
    return World(tuple("j" + "".join(map(str, j)) for j in jobs),
                 tuple("r" + str(t) for t in tools), tuple(menus))


def network(n, edges, directed):
    arcs = {edge: i for i, edge in enumerate(edges)}
    if not directed:
        arcs.update({(b, a): i for i, (a, b) in enumerate(edges)})
    nodes = range(n)
    jobs = list((permutations if directed else combinations)(nodes, 2))
    menus = []
    for start, end in jobs:
        routes = []
        stack = [(start, frozenset((start,)), ())]
        while stack:
            current, visited, path = stack.pop()
            if current == end:
                routes.append(path)
                continue
            for target in nodes:
                if target not in visited and (current, target) in arcs:
                    stack.append((target, visited | {target}, path + (arcs[current, target],)))
        if not routes:
            return None
        # Shortest first. Tie order uses edge indices in traversal order.
        first = sorted(routes, key=lambda p: (len(p), p))
        second = sorted(routes, key=lambda p: (len(p), tuple(-e for e in p)))
        menus.append(tuple(tuple(sum(1 << e for e in p) for p in order)
                           for order in (first, second)))
    return World(tuple(f"j{a}{b}" for a, b in jobs),
                 tuple(f"r{a}{b}" for a, b in edges), tuple(menus))


def undirected():
    possible = tuple(combinations(range(4), 2))
    for size in range(3, len(possible) + 1):
        for edges in combinations(possible, size):
            world = network(4, edges, False)
            if world is not None:
                yield world


def episodes(world):
    """Indices are public for replay, never sent to the observer."""
    n = len(world.queries)
    for offset, step, mode in product(range(n), (1, -1), (0, 1)):
        yield offset, step, mode, -1, -1
        for failed, since in product(range(len(world.resources)), (0, n // 2)):
            yield offset, step, mode, failed, since


def ask(case, tick, size):
    offset, step, first_mode, _, _ = case
    return (offset + step * tick) % size, first_mode ^ (tick // size)


def perform(world, query, mode, inactive):
    """Return an outcome and unordered resource marks. Failure leaves none."""
    for bundle in world.menu[query][mode]:
        if not bundle & inactive:
            return 1, bundle
    return 0, 0


def unchanged(world, query, mode, marks, old):
    return marks


def training(world, decorate=unchanged):
    rows = []
    for mode in range(2):
        for query in range(len(world.queries)):
            outcome, marks = perform(world, query, mode, 0)
            rows.append([query, mode, outcome, decorate(world, query, mode, marks, True)])
    return rows
