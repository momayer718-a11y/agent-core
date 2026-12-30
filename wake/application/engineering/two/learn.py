"""Learn from start order and observed responses. No true port assignment here."""

import itertools


def relabel(mask: int, labels: tuple) -> int:
    return sum(1 << labels[i] for i in range(len(labels)) if mask & (1 << i))


def contexts(history: list[tuple]) -> list[tuple]:
    """Compress monotone observations and infer pairwise changes of one input."""
    n = len(history[0][0])
    positives = [set() for _ in range(n)]
    negatives = [set() for _ in range(n)]
    counts = [0] * n
    for order, installed in history:
        earlier = 0
        for port in order:
            fresh = bool(installed & (1 << port))
            counts[port] += 1 if fresh else -1
            (positives if fresh else negatives)[port].add(earlier)
            earlier |= 1 << port

    # Hypothesis for the third rule only. A single added predecessor that
    # changes a return connects those ports. Close links transitively.
    component = [1 << i for i in range(n)]
    for port in range(n):
        for earlier, later in itertools.product(positives[port], negatives[port]):
            added = later ^ earlier
            if earlier & later == earlier and added.bit_count() == 1:
                merged = component[port] | component[added.bit_length() - 1]
                component = [merged if m & merged else m for m in component]

    summary = []
    for i, vote in enumerate(counts):
        yes, no = positives[i], negatives[i]
        maximal = sorted(x for x in yes if not any(x != y and x & y == x for y in yes))
        minimal = sorted(x for x in no if not any(x != y and x & y == y for y in no))
        summary.append(("+" if vote > 0 else "-" if vote < 0 else "?",
                        maximal, minimal, component[i]))
    return summary


def freeze(history: list[tuple], feasible: list[tuple], labels: tuple) -> list:
    """Append the separate closed-model possibilities, then rename every port."""
    summary = contexts(history)
    rows = [None] * len(labels)
    for port, (vote, free, busy, joined) in enumerate(summary):
        rows[labels[port]] = [
            vote,
            sorted(relabel(x, labels) for x in free),
            sorted(relabel(x, labels) for x in busy),
            relabel(joined, labels),
            sorted({relabel(world[port], labels) for world in feasible}),
        ]
    return rows
