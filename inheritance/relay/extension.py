"""Irreversible tour cancellations under rising venue coverage requirements."""

from dataclasses import dataclass


@dataclass
class _Level:
    k: int
    possible: int  # bit m means that retained mask m has not been ruled out
    certain: int = 0
    floor: int = 0


def _bits(family):
    while family:
        bit = family & -family
        yield bit.bit_length() - 1
        family ^= bit


def _downsets(size):
    """Bit i in down[m] means i is a subset of retained mask m."""
    down = [1]
    for mask in range(1, size):
        low = mask & -mask
        rest = down[mask ^ low]
        down.append(rest | (rest << low))
    return down


def _plan(levels, down, loss, cancel):
    # Find the minimum peak first. Only then is it safe to keep one
    # minimum-sum prefix per mask, since a future peak can hide an earlier one.
    by_rank = sorted(range(len(loss)), key=cancel.__getitem__)
    rank = {mask: index for index, mask in enumerate(by_rank)}

    def sweep(cap):
        # Triples are sorted so the first predecessor encountered for
        # each new mask is optimal among all of its feasible supersets.
        states = [(0, (), len(loss) - 1)]
        for level in levels:
            pending = level.possible
            following = []
            for score, history, previous in states:
                new = pending & down[previous]
                pending ^= new
                for mask in _bits(new):
                    regret = loss[mask] - level.floor
                    if cap is None:
                        following.append((max(score, regret), (), mask))
                    elif regret <= cap:
                        following.append(
                            (score + regret, history + (rank[mask],), mask)
                        )
                if not pending:
                    break
            states = sorted(following)
        return states[0]

    peak, _, _ = sweep(None)
    total, ranks, _ = sweep(peak)
    return peak, total, [by_rank[r] for r in ranks]


def extend(items, prices, protected, n_venues, k, tour):
    """Return a canonical nested plan for all reachable targets k..n_venues."""
    protected = frozenset(protected)
    names = sorted(set(items) - protected)
    bit = {name: 1 << i for i, name in enumerate(names)}
    size = 1 << len(names)
    full = size - 1
    down = _downsets(size)
    cancel = [tuple(s for s in names if not mask & bit[s]) for mask in range(size)]
    loss = [sum(prices[s] for s in row) for row in cancel]
    at_most = {}
    family = 0
    for mask in sorted(range(size), key=loss.__getitem__):
        family |= 1 << mask
        at_most[loss[mask]] = family
    levels = [_Level(q, down[full]) for q in range(k, n_venues + 1)]

    def probe(index, required):
        mandatory = protected.union(names[i] for i in _bits(required))
        answers = tour(prices, mandatory, levels[index].k)
        winners = 0
        proved = 0
        optimum = None
        for row in answers:
            mask = full ^ sum(bit[s] for s in row)
            winners |= 1 << mask
            proved |= down[mask]
            optimum = loss[mask]

        # Feasible masks also work at lower coverage and under deletions.
        for level in levels[: index + 1]:
            level.certain |= proved
        # Every superset of required is required | subset_of_complement.
        # Ties are exhaustive, so equally cheap non-winners are impossible.
        excluded = down[full ^ required] << required
        if optimum is not None:
            excluded &= at_most[optimum] & ~winners
        for level in levels[index:]:
            level.possible &= ~excluded
        return optimum

    first_impossible = None
    for index, level in enumerate(levels):
        floor = probe(index, 0)
        if floor is None:
            first_impossible = level.k
            levels = levels[:index]
            break
        level.floor = floor

    peak, total, path = None, None, []
    while levels:
        peak, total, path = _plan(levels, down, loss, cancel)
        for index in reversed(range(len(levels))):
            level = levels[index]
            target = path[index]
            while level.possible & (1 << target) and not level.certain & (1 << target):
                # The smallest numeric unproved subset has all proper
                # subsets proved. Each failure is thus a minimal conflict.
                unknown = down[target] & ~level.certain
                probe(index, next(_bits(unknown)))
            if not level.possible & (1 << target):
                break
        else:
            break

    return {
        "first_impossible": first_impossible,
        "peak_regret": peak,
        "total_regret": total,
        "steps": [
            {
                "k": level.k,
                "cancel": list(cancel[mask]),
                "independent_loss": level.floor,
                "loss": loss[mask],
                "regret": loss[mask] - level.floor,
            }
            for level, mask in zip(levels, path, strict=True)
        ],
    }
