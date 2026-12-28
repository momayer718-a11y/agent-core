"""Minimum-cost cancellations for a monotone conflict oracle."""


def _positions(mask):
    while mask:
        bit = mask & -mask
        yield bit.bit_length() - 1
        mask ^= bit


def repair(items, prices, protected, ask, discover):
    """Return all minimum-cost cancellation sets, in deterministic order."""
    if not items:
        return [()]

    # With every show protected, one direct feasibility test is sufficient.
    if len(protected) == len(items):
        return [] if ask([items])[0] else [()]

    index = {name: i for i, name in enumerate(items)}
    edges = set()
    for conflict in discover(items, ask):
        edge = 0
        for name in conflict:
            if name not in protected:
                edge |= 1 << index[name]
        if not edge:
            return []
        edges.add(edge)
    if not edges:
        return [()]

    # Projection onto cancellable shows may create redundant supersets.
    needed = []
    for edge in sorted(edges, key=lambda x: (x.bit_count(), x)):
        if protected and any(edge & prev == prev for prev in needed):
            continue
        needed.append(edge)

    # Bits of a state stand for conflicts still to hit. Every feasible
    # extension must hit the first one, so branch only on its members.
    covers = [0] * len(items)
    for j, edge in enumerate(needed):
        for i in _positions(edge):
            covers[i] |= 1 << j
    choices = [
        [(1 << i, prices[items[i]], covers[i]) for i in _positions(edge)]
        for edge in needed
    ]

    def options(state):
        return choices[(state & -state).bit_length() - 1]

    # Compute optimal suffix costs without storing nonoptimal solution sets.
    # Children are proper submasks and thus precede parents in numeric order.
    full = (1 << len(choices)) - 1
    seen = {full}
    pending = [full]
    while pending:
        state = pending.pop()
        for _, _, cover in options(state):
            child = state & ~cover
            if child and child not in seen:
                seen.add(child)
                pending.append(child)

    cost = {0: 0}
    for state in sorted(seen):
        cost[state] = min(
            price + cost[state & ~cover] for _, price, cover in options(state)
        )

    # Partition optima by the first cancelled member of the current edge.
    # Later branches forbid earlier members, avoiding duplicate permutations.
    results = []
    stack = [(full, 0, 0)]
    while stack:
        state, cancelled, forbidden = stack.pop()
        if not state:
            results.append(tuple(items[i] for i in _positions(cancelled)))
            continue
        for bit, price, cover in options(state):
            child = state & ~cover
            if not (bit & forbidden) and price + cost[child] == cost[state]:
                stack.append((child, cancelled | bit, forbidden))
            forbidden |= bit
    return results
