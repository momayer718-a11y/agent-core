"""Exact cancellation planning and worst-case pricing policy, entirely in memory."""

from functools import cache


def _min_over_supersets(values):
    """For every mask p, minimize over all masks containing p, in place."""
    bit = 1
    while bit < len(values):
        for p in range(len(values)):
            if not (p & bit):
                values[p] = min(values[p], values[p | bit])
        bit <<= 1
    return values


def _outcomes(job, offers):
    items = job["items"]
    names = sorted(set(items) - set(job["locked"]))
    bits = {name: 1 << i for i, name in enumerate(names)}
    labels = [
        tuple(name for name in names if mask & bits[name])
        for mask in range(1 << len(names))
    ]
    # Each forbidden group must lose some member. Locked-only groups
    # therefore have mask zero and make their site unreachable.
    sites = [
        [sum(bits.get(name, 0) for name in set(group)) for group in site]
        for site in job["sites"]
    ]
    coverage = [
        sum(all(group & mask for group in site) for site in sites)
        for mask in range(len(labels))
    ]
    # Cancelling all unlocked items weakly maximizes coverage.
    stages = range(job["start"], coverage[-1] + 1)
    feasible = [[m for m, count in enumerate(coverage) if count >= k] for k in stages]

    def first(offer):
        prices = dict(zip(items, offer))
        loss = [sum(prices[name] for name in label) for label in labels]
        base = [min(loss[m] for m in valid) for valid in feasible]
        inf = len(stages) * loss[-1] + 1

        # Pass 1. For each previous mask, minimize peak regret over the suffix.
        suffix = [0] * len(labels)
        for t in reversed(range(len(stages))):
            values = [inf] * len(labels)
            for m in feasible[t]:
                values[m] = max(loss[m] - base[t], suffix[m])
            suffix = _min_over_supersets(values)
        cap = suffix[0]

        # Pass 2. With the global peak fixed, minimize additive regret.
        # At the first stage only, also compare the first list. Later
        # lexicographic ties cannot change the answer to the first question.
        suffix = [0] * len(labels)
        for t in reversed(range(len(stages))):
            values = [inf] * len(labels)
            for m in feasible[t]:
                regret = loss[m] - base[t]
                if regret <= cap and suffix[m] < inf:
                    values[m] = regret + suffix[m]
            if t == 0:
                return min((values[m], labels[m]) for m in feasible[t])[1]
            suffix = _min_over_supersets(values)
        raise ValueError("initial coverage is unreachable")

    return [first(offer) for offer in offers]


def solve(job, call):
    """Return an optimal tree. No external record is required."""
    items, fees = job["items"], job["fees"]
    offers = sorted(set(map(tuple, job["offers"])))
    outcomes = _outcomes(job, offers)
    order = sorted(range(len(items)), key=lambda j: (fees[j], items[j]))

    def partition(rows, j):
        groups = {}
        for r in rows:
            groups.setdefault(offers[r][j], []).append(r)
        return {v: tuple(group) for v, group in groups.items()}

    @cache
    def best(rows):
        if all(outcomes[r] == outcomes[rows[0]] for r in rows):
            return 0, None
        cost, choice = sum(fees) + 1, None
        for j in order:
            if fees[j] >= cost:
                break
            groups = partition(rows, j)
            if len(groups) < 2:
                continue
            worst = fees[j] + max(best(child)[0] for child in groups.values())
            if worst < cost:
                cost, choice = worst, j
        return cost, choice

    def tree(rows):
        _, j = best(rows)
        if j is None:
            return {"cancel": list(outcomes[rows[0]])}
        return {
            "ask": items[j],
            "branches": {
                str(v): tree(child) for v, child in sorted(partition(rows, j).items())
            },
        }

    rows = tuple(range(len(offers)))
    return {"worst": best(rows)[0], "tree": tree(rows)}
