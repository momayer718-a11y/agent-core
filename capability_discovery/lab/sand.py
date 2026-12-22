"""Exact irreversible cancellation planning and adaptive offer identification."""

from functools import cache


def _options(job):
    """Enumerate cancellations as masks of unlocked names in lexical order."""
    free = sorted(set(job["items"]) - set(job["locked"]))
    bits = {name: 1 << i for i, name in enumerate(free)}
    sites = [
        [sum(bits.get(name, 0) for name in set(group)) for group in site]
        for site in job["sites"]
    ]
    # Each forbidden group must lose at least one member for the site to work.
    # A group containing only locked names therefore makes the site unavailable.
    names = []
    coverage = []
    for mask in range(1 << len(free)):
        names.append(tuple(name for name in free if mask & bits[name]))
        coverage.append(sum(all(mask & group for group in site) for site in sites))
    stages = [
        [mask for mask, count in enumerate(coverage) if count >= target]
        for target in range(job["start"], max(coverage) + 1)
    ]
    return names, stages


def _superset_min(values):
    """For each mask, minimize over all its supersets in O(n * 2**n)."""
    best = values.copy()
    bit = 1
    while bit < len(best):
        for mask in range(len(best)):
            if not mask & bit:
                best[mask] = min(best[mask], best[mask | bit])
        bit <<= 1
    return best


def _first_cancel(loss, names, stages):
    # Every finite sum of regrets is strictly below this integer.
    infinity = len(stages) * max(loss) + 1
    regret = []
    for feasible in stages:
        baseline = min(loss[m] for m in feasible)
        regret.append([(m, loss[m] - baseline) for m in feasible])

    # Pass 1 minimizes the global peak. A suffix's own optimal peak may be
    # irrelevant once a larger earlier regret is fixed, so optimize sums anew.
    peaks = [0] * len(loss)
    for stage in reversed(regret):
        tail = _superset_min(peaks)
        peaks = [infinity] * len(loss)
        for mask, extra in stage:
            peaks[mask] = max(extra, tail[mask])
    cap = min(peaks)

    totals = [0] * len(loss)
    for stage in reversed(regret):
        tail = _superset_min(totals)
        totals = [infinity] * len(loss)
        for mask, extra in stage:
            if extra <= cap and tail[mask] < infinity:
                totals[mask] = extra + tail[mask]
    # The first differing list decides the sequence tie. Later lists can only
    # break ties between schedules with the same first list, which we needn't emit.
    return min(zip(totals, names))[1]


def solve(job, call):
    """Return one deterministic minimax tree. No external records are required."""
    items = job["items"]
    fees = job["fees"]
    offers = sorted({tuple(row) for row in job["offers"]})
    names, stages = _options(job)
    index = {name: i for i, name in enumerate(items)}
    columns = [tuple(index[name] for name in group) for group in names]
    answers = []
    for row in offers:
        losses = [sum(row[i] for i in group) for group in columns]
        answers.append(_first_cancel(losses, names, stages))

    @cache
    def plan(rows):
        first = answers[rows[0]]
        if all(answers[r] == first for r in rows):
            return 0, {"cancel": list(first)}

        best_fee = sum(fees) + 1
        best_tree = None
        # Even a locked item's price may identify a correlated offer.
        for i, name in enumerate(items):
            if fees[i] >= best_fee:
                continue
            groups = {}
            for r in rows:
                groups.setdefault(offers[r][i], []).append(r)
            if len(groups) == 1:
                continue
            children = {v: plan(tuple(groups[v])) for v in sorted(groups)}
            cost = fees[i] + max(fee for fee, _ in children.values())
            if cost < best_fee:
                best_fee = cost
                best_tree = {
                    "ask": name,
                    "branches": {str(v): tree for v, (_, tree) in children.items()},
                }
        # Distinct answers imply some offer column varies over the rows.
        assert best_tree is not None
        return best_fee, best_tree

    worst, tree = plan(tuple(range(len(offers))))
    return {"worst": worst, "tree": tree}
