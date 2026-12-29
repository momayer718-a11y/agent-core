"""Independent layer propagation, without selecting an old layout."""
from collections import Counter
from fractions import Fraction as Q
from functools import cache
from itertools import combinations


# Reverse edge numbering, independent of the table used for route masks.
EDGES = list(reversed(list(combinations(range(6), 2))))
BIT = {pair: 1 << i for i, pair in enumerate(EDGES)}
PRIMARY = BIT[0, 1]
INCIDENT = [sum(b for ij, b in BIT.items() if z in ij) for z in (0, 1)]


@cache
def step_options(graph, pair):
    start, finish = pair
    layer = [(start, 0)]
    seen = set()
    for depth in range(6):
        target = [path for u, path in layer if u == finish]
        if target:
            return depth, tuple(target)
        seen.update(u for u, _ in layer)
        layer = [(v, path | bit) for u, path in layer for v in range(6)
                 if v not in seen and (bit := BIT[min(u, v), max(u, v)]) & graph]
    return 9, ()


def moves(graph, job, h):
    length, options = step_options(graph, job)
    return options if length <= h else (BIT[job],)


def enough(graph):
    return all((graph & mask).bit_count() >= 2 for mask in INCIDENT)


def check(m, h):
    # graph is the exact current set. schedule gives pending expirations.
    layers = {(PRIMARY, ()): 1}
    for _ in range(m):
        nxt = Counter()
        for (graph, schedule), mass in layers.items():
            for job in EDGES[:-1]:
                choices = moves(graph, job, h)
                share = mass if len(choices) == 1 else Q(mass, len(choices))
                for used in choices:
                    updated = graph | used
                    if used & PRIMARY or step_options(updated ^ PRIMARY, (0, 1))[1]:
                        continue  # cannot lose these segments before day one
                    timers = tuple(z & ~used for z in schedule)+(used,)
                    nxt[updated, timers] += share
        layers = nxt
    gap = sum(layers.values())*6**m
    layers = {(graph ^ PRIMARY, timers): v for (graph, timers), v in layers.items()
              if enough(graph ^ PRIMARY)}
    for _ in range(m):
        nxt = Counter()
        for (graph, schedule), mass in layers.items():
            for job in EDGES[:6]:
                assert min(job) >= 2
                choices = moves(graph, job, h)
                share = mass if len(choices) == 1 else Q(mass, len(choices))
                for used in choices:
                    updated = (graph & ~schedule[0]) | used
                    if enough(updated):
                        timers = tuple(z & ~used for z in schedule[1:])
                        nxt[updated, timers] += share
        layers = nxt
    live = sum(v for (g, _), v in layers.items() if step_options(g, (0, 1))[1])
    # With h<=2, 01 cannot affect a tips-only shortest path.
    # With h>=3, a survivor has named all four tips by their deadlines,
    # so the punctual tree never loses an arm and never grows a bypass.
    alt = live if h <= 2 else 0
    return m, h, 14**m*6**m, gap, live, alt, live-alt


def audit():
    return [check(m, h) for m in (4, 5) for h in range(1, 6)]


if __name__ == '__main__':
    print(audit())
