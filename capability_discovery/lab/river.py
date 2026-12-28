"""Exact irreversible scheduling followed by weighted adaptive identification."""

from functools import cache
from itertools import combinations


def _layers(job):
    """Compile price-independent choices and transitions once for all offers."""
    sites = [[frozenset(group) for group in site] for site in job["sites"]]
    relevant = {item for site in sites for group in site for item in group}
    free = sorted(relevant.difference(job["locked"]))
    coverage = {}
    for size in range(len(free) + 1):
        for subset in combinations(free, size):
            cancel = frozenset(subset)
            # Every forbidden group at a playable site must lose a member.
            coverage[cancel] = sum(
                all(cancel & group for group in site) for site in sites
            )

    previous = {frozenset()}
    for target in range(job["start"], max(coverage.values()) + 1):
        legal = [s for s, count in coverage.items() if count >= target]
        transitions = []
        for old in previous:
            for new in legal:
                if old <= new and all(
                    coverage[new - {name}] < target for name in new - old
                ):
                    # Any unnecessary new cancellation could be deferred one
                    # stage, strictly improving the sum without raising the peak.
                    transitions.append((old, new))
        yield legal, transitions
        previous = {new for _, new in transitions}


def _first(layers, prices):
    @cache
    def loss(cancel):
        return sum(prices[name] for name in cancel)

    # First find the smallest feasible cap on peak regret.
    peaks = {frozenset(): 0}
    scored = []
    for legal, transitions in layers:
        floor = min(map(loss, legal))
        next_peaks = {}
        edges = []
        for old, new in transitions:
            regret = loss(new) - floor
            edges.append((old, new, regret))
            peak = max(peaks[old], regret)
            if new not in next_peaks or peak < next_peaks[new]:
                next_peaks[new] = peak
        peaks = next_peaks
        scored.append(edges)
    cap = min(peaks.values())

    # A later peak may mask an earlier one. Revisit *all* paths under the
    # optimal cap instead of retaining just the smallest-peak prefix per state.
    # Later lexicographic ties cannot change the first cancellation list.
    best = {frozenset(): (0, ())}
    for stage, edges in enumerate(scored):
        following = {}
        for old, new, regret in edges:
            if regret > cap or old not in best:
                continue
            total, first = best[old]
            key = (total + regret, first if stage else tuple(sorted(new)))
            if new not in following or key < following[new]:
                following[new] = key
        best = following
    return min(best.values())[1]


def solve(job, call):
    """Return a minimum-worst-fee tree. No external oracle is needed."""
    items, fees = job["items"], job["fees"]
    rows = tuple(dict.fromkeys(tuple(row) for row in job["offers"]))
    layers = tuple(_layers(job))
    outcomes = [_first(layers, dict(zip(items, row))) for row in rows]
    # Even a locked or otherwise irrelevant actor can reveal another price.
    order = sorted(range(len(items)), key=lambda j: (fees[j], items[j]))

    @cache
    def design(active):
        label = outcomes[active[0]]
        if all(outcomes[i] == label for i in active):
            return 0, {"cancel": list(label)}

        best_cost = None
        for j in order:
            if best_cost is not None and fees[j] >= best_cost:
                break
            groups = {}
            for i in active:
                groups.setdefault(rows[i][j], []).append(i)
            if len(groups) < 2:
                continue
            children = {
                str(value): design(tuple(groups[value])) for value in sorted(groups)
            }
            cost = fees[j] + max(subcost for subcost, _ in children.values())
            if best_cost is None or cost < best_cost:
                best_cost = cost
                tree = {
                    "ask": items[j],
                    "branches": {v: node for v, (_, node) in children.items()},
                }
        return best_cost, tree

    worst, tree = design(tuple(range(len(rows))))
    return {"worst": worst, "tree": tree}
