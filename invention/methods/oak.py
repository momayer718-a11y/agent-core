from math import comb


def _bits(mask):
    while mask:
        bit = mask & -mask
        yield bit
        mask ^= bit


def _refine(frontier, edges, new):
    """Update the unexplored minimal hitting sets when a new edge is learned."""
    for omit in frontier:
        if omit & new:
            yield omit
            continue
        # Each omitted item needs an edge hit only by it. Adding an item
        # common to all those witnesses would destroy its last witness.
        private = {}
        for edge in edges:
            hit = edge & omit
            if hit & (hit - 1) == 0:
                private[hit] = private.get(hit, edge) & edge
        choices = new
        for forbidden in private.values():
            choices &= ~forbidden
        for bit in _bits(choices):
            yield omit | bit


def _minimize(candidate, negatives, probe, edges):
    n = candidate.bit_count()
    sizes = [e.bit_count() for e in edges]
    prior = [0] + [(1 + sizes.count(k)) / comb(n, k) for k in range(1, min(n, 4) + 1)]
    fixed = 0
    while fixed != candidate:
        free = candidate ^ fixed
        # All prior negatives containing fixed give a deletion bound.
        gap = free
        bounded = False
        for neg in negatives:
            if fixed & ~neg == 0:
                diff = candidate & ~neg
                if diff.bit_count() <= gap.bit_count():
                    gap, bounded = diff, True
        prefix = [0]
        for bit in _bits(gap):
            prefix.append(prefix[-1] | bit)
        m, q = free.bit_count(), fixed.bit_count()

        # Split heuristic only. Mix small sizes with a weak uniform-size
        # prior. No size assumption affects which side survives a probe.
        def weight(t, q=q):
            if t < 0:
                return 0
            sparse = sum(comb(t, r) * w for r, w in enumerate(prior[q:]))
            return sparse + 1 / (500 * (n - t + 1) * comb(n - t, q))

        # Find longest deletion preserving a conflict. The next item is
        # essential. If fixed may itself conflict, use a virtual upper bound.
        lo, hi = 0, len(prefix) - bounded
        while hi > lo + 1:
            target = weight(m - lo) + weight(m - hi)
            mid = min(range(lo + 1, hi), key=lambda i: abs(2 * weight(m - i) - target))
            subset = candidate ^ prefix[mid]
            if probe(subset):
                lo = mid
            else:
                negatives.add(subset)
                hi = mid
        candidate ^= prefix[lo]
        if lo == m:
            break
        fixed |= prefix[lo + 1] ^ prefix[lo]
    return candidate


def solve(items, ask):
    universe = (1 << len(items)) - 1

    def group(mask):
        return tuple(items[bit.bit_length() - 1] for bit in _bits(mask))

    def probe(mask):
        return ask([group(mask)])[0]

    negatives = {0}
    edges = []
    frontier = [0]
    while frontier:
        candidate = universe ^ frontier[-1]
        if candidate in negatives or not probe(candidate):
            negatives.add(candidate)
            frontier.pop()
        else:
            new = _minimize(candidate, negatives, probe, edges)
            frontier = list(_refine(frontier, edges, new))
            edges.append(new)
    return [group(edge) for edge in edges]
