"""Uniform touring programme under monotone venue constraints."""


def _bits(mask):
    while mask:
        bit = mask & -mask
        yield bit
        mask ^= bit


def _relaxed(rooms, k, costs):
    """Branch on a necessary union of observed obstructions."""
    answers = []
    best = None
    start = [v.bad for v in rooms]
    stack = [(start, k, 0, 0)]
    while stack:
        groups, needed, removed, loss = stack.pop()
        if best is not None and loss > best:
            continue
        # Empty list means all known obstacles were hit. A zero obstacle
        # means this venue is impossible given the choices on this branch.
        active = [g for g in groups if g and 0 not in g]
        needed -= sum(not g for g in groups)
        if needed <= 0:
            if best is None or loss < best:
                answers.clear()
                best = loss
            answers.append(removed)
            continue
        if len(active) < needed or best == loss:
            continue
        # A feasible plan must satisfy at least one of any m-needed+1
        # active rooms. It must therefore hit this union of their obstacles.
        leaders = sorted((min(g, key=int.bit_count) for g in active), key=int.bit_count)
        pivot = 0
        for mask in leaders[: len(active) - needed + 1]:
            pivot |= mask
        branches = []
        # Branch on the first cancelled bit of the union. Forbid earlier
        # bits in subsequent branches, so each answer has a unique path.
        skipped = 0
        for bit in _bits(pivot):
            price = loss + costs[bit]
            if best is not None and price > best:
                break
            rest = [[f & ~skipped for f in g if not f & bit] for g in active]
            branches.append((rest, needed, removed | bit, price))
            skipped |= bit
        stack.extend(reversed(branches))
    return answers


class _Room:
    """Antichains of observed failures and successes for this venue only."""

    def __init__(self, check, required):
        self.check = check
        self.bad = []
        self.ok = [] if required else [0]

    def known(self, show):
        if any(b & show == b for b in self.bad):
            return True
        if any(s & show == show for s in self.ok):
            return False
        return None

    def ask(self, probes):
        pending = list(dict.fromkeys(p for p in probes if self.known(p) is None))
        if not pending:
            return
        results = self.check(pending)
        for p, bad in zip(pending, results, strict=True):
            if self.known(p) is not None:
                continue
            if bad:
                self.bad = [b for b in self.bad if b & p != p]
                self.bad.append(p)
            else:
                self.ok = [s for s in self.ok if s & p != s]
                self.ok.append(p)

    def cuts(self, show):
        """Propose probes only. No guess here may become a constraint."""
        # Any conflict inside show must meet every gap to an observed
        # safe set. Prefer a small gap and try dropping cheaper bits first.
        gaps = sorted((show & ~s for s in self.ok), key=lambda c: (c.bit_count(), c))
        forced = 0
        for g in gaps:
            if g.bit_count() == 1:
                forced |= g
        undecided = show ^ forced
        span = list(_bits(undecided))
        for g in gaps:
            if not g & forced:
                span = list(_bits(g))
                break
        n = len(span)
        positions = {max(1, round(n * f)) for f in (0.2, 0.5)}
        current = show
        out = []
        for i, bit in enumerate(span, 1):
            current ^= bit
            if i in positions:
                out.append(current)
        if forced and all(g & forced for g in gaps):
            out.append(forced)
        return out

    def probe(self, show, speculate):
        """Resolve this show, trying to shrink a prior obstacle en route."""
        residual = [b & show for b in self.bad if self.known(b & show) is None]
        if residual:
            part = min(residual, key=int.bit_count)
            gap = min(
                (
                    (b & ~p).bit_count()
                    for b in self.bad
                    if b & show == part
                    for p in self.ok
                    if b & ~p & ~show
                ),
                default=part.bit_count(),
            )
            probes = [part]
            if gap <= 3:
                probes.append(show)
            if gap > 2:
                probes.extend(self.cuts(part))
            self.ask(probes)
            if self.known(part):
                return
        elif speculate and not self.bad:
            self.ask([show, *self.cuts(show)])
            return
        self.ask([show])
        if self.known(show):
            self.ask(self.cuts(show))


def tour(items, prices, protected, venues, k, ask):
    """Return every minimum-loss uniform cancellation, in deterministic order."""
    # Masks represent optional items only. Every probe includes protected items.
    names = sorted((i for i in items if i not in protected), key=lambda i: prices[i])
    required = tuple(i for i in items if i in protected)
    full = (1 << len(names)) - 1
    costs = {1 << i: prices[name] for i, name in enumerate(names)}

    def describe(mask):
        return tuple(names[b.bit_length() - 1] for b in _bits(mask))

    rooms = [
        _Room(
            lambda batch, v=v: ask(v, [required + describe(p) for p in batch]), required
        )
        for v in venues
    ]
    while True:
        # The relaxed value is a lower bound. Once any candidate passes,
        # every true optimum belongs to this same batch of equal-cost plans.
        candidates = _relaxed(rooms, k, costs)
        if not candidates:
            return []
        accepted = []
        for index, c in enumerate(candidates):
            show = full ^ c
            while True:
                states = [v.known(show) for v in rooms]
                if states.count(False) >= k:
                    accepted.append(describe(c))
                    break
                if states.count(True) > len(rooms) - k:
                    break
                room = rooms[states.index(None)]
                if accepted and len(candidates) - index <= 8:
                    batch = [show]
                    for alt in candidates[index + 1 :]:
                        if len(batch) >= 6:
                            break
                        other = full ^ alt
                        prior = [v.known(other) for v in rooms]
                        if (
                            prior.count(False) < k
                            and prior.count(True) <= len(rooms) - k
                            and prior.index(None) == states.index(None)
                        ):
                            batch.append(other)
                    room.ask(batch)
                else:
                    room.probe(show, any(v.bad for v in rooms))
        if accepted:
            return accepted
