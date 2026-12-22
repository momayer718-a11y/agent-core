"""Exact weighted cancellation for a threshold of monotone venues.

Queries, evidence, and search state are private to one call of tour.
"""

from heapq import heappop, heappush


def _bits(mask):
    while mask:
        b = mask & -mask
        yield b
        mask ^= b


class _Venue:
    """On optional bits, with all protected items always present."""

    def __init__(self, name, ask, unpack, fixed):
        self.name = name
        self.ask = ask
        self.unpack = unpack
        self.fixed = fixed
        self.no = []
        self.yes = [] if fixed else [0]
        self.reduced = set()

    def status(self, mask):
        """Return a failing submask (including 0), -1 for safe, None for unknown."""
        for e in self.no:
            if mask & e == e:
                return e
        for e in self.yes:
            if mask & e == mask:
                return -1
        return None

    def query(self, masks):
        pending = dict.fromkeys(m for m in masks if self.status(m) is None)
        if pending:
            labels = self.ask(self.name, [self.fixed + self.unpack(m) for m in pending])
            for m, bad in zip(pending, labels, strict=True):
                if self.status(m) is not None:
                    continue
                if bad:
                    self.no = [e for e in self.no if e & m != m]
                    self.no.append(m)
                else:
                    self.yes = [e for e in self.yes if m & e != e]
                    self.yes.append(m)
        return [self.status(m) for m in masks]

    def shrink(self, mask, costs, depth):
        """Shrink a failing set along suffixes of increasing value.

        Each search drops a safe-to-discard prefix of cheap bits. The
        bit at the transition is retained for the next search. We may
        stop before a minimal witness: any failing subset is sufficient.
        """
        if mask in self.reduced:
            return mask
        fixed = 0
        while mask:
            suffix = [mask | fixed]
            for b in _bits(mask):
                suffix.append(suffix[-1] ^ b)
            lo = 0
            end = self.status(fixed)
            if end is not None and end != -1:
                return fixed
            # A sentinel after the final suffix permits a failing protected
            # core, or a complete witness consisting of the fixed bits.
            hi = len(suffix) - (end == -1)
            while hi > lo + 1:
                step = (hi - lo) / 3
                cuts = sorted({lo + round(step), lo + round(2 * step)})
                flags = self.query([suffix[i] for i in cuts])
                for i, flag in zip(cuts, flags):
                    if flag == -1:
                        hi = i
                        break
                    lo = i
            if lo == len(suffix) - 1:
                self.reduced.add(fixed)
                return fixed
            bit = suffix[lo] ^ suffix[hi]
            fixed |= bit
            mask = suffix[lo] ^ fixed
            if mask and fixed.bit_count() >= depth and costs[bit] < costs[mask & -mask]:
                break
        self.reduced.add(mask | fixed)
        return mask | fixed


def _one_more(houses, optional, prices, repair):
    """The feasible region is now a union. Solve only competitive venues."""
    best = None
    results = {}
    bit = {name: 1 << i for i, name in enumerate(optional)}

    def projected_oracle(v, frozen):
        # Passing the empty group must be safe. The caller checks the
        # protected + frozen core before constructing this oracle.
        def rehearse(batch):
            masks = [frozen | sum(bit[x] for x in set(group)) for group in batch]
            return tuple(flag != -1 for flag in v.query(masks))

        return rehearse

    for v in houses:
        frozen = sum(b for x, b in bit.items() if best is not None and prices[x] > best)
        if v.query([frozen])[0] != -1:
            continue
        remaining = tuple(x for x in optional if not frozen & bit[x])

        choices = repair(
            remaining,
            {x: prices[x] for x in remaining},
            frozenset(),
            projected_oracle(v, frozen),
        )
        for choice in choices:
            value = sum(prices[x] for x in choice)
            if best is None or value < best:
                results.clear()
                best = value
            if value == best:
                results[frozenset(choice)] = tuple(sorted(choice, key=bit.__getitem__))
    return sorted(results.values())


def _ties(houses, k, masks):
    """Check the remaining equal-cost candidates, batching by venue."""
    good = dict.fromkeys(masks, 0)
    bad = dict.fromkeys(masks, 0)
    unknown = []
    allowed = len(houses) - k
    for v in houses:
        todo = []
        for mask in masks:
            flag = v.status(mask)
            if flag is None:
                todo.append(mask)
            elif flag == -1:
                good[mask] += 1
            else:
                bad[mask] += 1
        unknown.append((v, todo))
    for v, todo in unknown:
        pending = [m for m in todo if good[m] < k and bad[m] <= allowed]
        for start in range(0, len(pending), 32):
            batch = pending[start : start + 32]
            for m, flag in zip(batch, v.query(batch)):
                if flag == -1:
                    good[m] += 1
                else:
                    bad[m] += 1
    return [m for m in masks if good[m] >= k]


def tour(items, prices, protected, venues, k, ask, repair):
    optional = sorted((x for x in items if x not in protected), key=prices.__getitem__)
    fixed = tuple(x for x in items if x in protected)
    costs = {1 << i: prices[x] for i, x in enumerate(optional)}
    full = (1 << len(optional)) - 1

    def unpack(mask):
        return tuple(optional[b.bit_length() - 1] for b in _bits(mask))

    if not items:
        return [()]
    houses = []
    for name in venues:
        v = _Venue(name, ask, unpack, fixed)
        if v.query([full])[0] == -1:
            k -= 1
            if k == 0:
                return [()]
        else:
            houses.append(v)
    if not optional:
        return []
    if (
        k == 1
        and repair is not None
        and (len(houses) == 1 or len(set(costs.values())) > 1)
    ):
        return _one_more(houses, optional, prices, repair)

    allowed = len(houses) - k
    depth = 3 if k == len(houses) > 1 else 2 if k > 1 or len(houses) == 1 else 1
    seen = {0}
    queue = [(0, 0)]
    while queue:
        cost, cancel = heappop(queue)
        active = full ^ cancel
        unknown = []
        bad = []
        good = 0
        for v in houses:
            e = v.status(active)
            if e is None:
                unknown.append(v)
            elif e == -1:
                good += 1
            else:
                bad.append((v, e))
        for v in unknown:
            if len(bad) > allowed or good >= k:
                break
            e = v.query([active])[0]
            if e == -1:
                good += 1
            else:
                bad.append((v, e))
        if good >= k:
            # Every proper predecessor of any tie costs strictly less,
            # so all possible ties are already queued.
            answer = [unpack(cancel)]
            while queue and queue[0][0] == cost:
                masks = []
                while queue and queue[0][0] == cost and len(masks) < 128:
                    masks.append(full ^ heappop(queue)[1])
                answer.extend(unpack(full ^ m) for m in _ties(houses, k, masks))
            return answer
        # Any feasible extension must fix one of allowed+1 blocked
        # venues, thus must cancel one member of the witness union.
        bad.sort(key=lambda pair: pair[1].bit_count())
        branches = 0
        for v, e in bad[: allowed + 1]:
            branches |= v.shrink(e, costs, depth)
        if not branches:
            return []
        for b in _bits(branches):
            child = cancel | b
            if child not in seen:
                seen.add(child)
                heappush(queue, (cost + costs[b], child))
    return []
