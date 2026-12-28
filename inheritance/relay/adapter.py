"""Solve the tour by presenting one monotone threshold oracle to repair."""


class _Upward:
    """Store just the inclusion-minimal witnesses of an upward-closed family."""

    def __init__(self):
        self.levels = {}

    def covers(self, mask):
        size = mask.bit_count()
        if mask in self.levels.get(size, ()):
            return True
        for width, level in self.levels.items():
            if width < size:
                for witness in level:
                    if mask & witness == witness:
                        return True
        return False

    def add(self, mask):
        # Two fresh observations from one batch can already imply each other.
        if self.covers(mask):
            return
        size = mask.bit_count()
        for width, level in self.levels.items():
            if width > size:
                self.levels[width] = {w for w in level if w & mask != mask}
        self.levels.setdefault(size, set()).add(mask)


class _Stage:
    """Facts and a scheduling heuristic, both scoped to this venue and tour."""

    def __init__(self, name):
        self.name = name
        self.bad = _Upward()
        self.good_complements = _Upward()
        self.conflicts = 0
        self.trials = 0

    def known(self, mask, full):
        if self.bad.covers(mask):
            return True
        if self.good_complements.covers(full ^ mask):
            return False
        return None

    def record(self, mask, full, conflict):
        self.trials += 1
        if conflict:
            self.conflicts += 1
            self.bad.add(mask)
        else:
            self.good_complements.add(full ^ mask)

    def rate(self):
        return (self.conflicts + 1) / (self.trials + 2)


def _schedule(pending, stages):
    """Prefer a full useful batch. Break ties by estimated quorum rank."""
    rates = [stage.rate() for stage in stages]
    coverage = [0] * len(stages)
    # A lightly tested venue can expose reusable bounds for future batches.
    # This is a heuristic bonus, not a statistical confidence guarantee.
    bonus = [(1 + stage.trials) ** -0.5 for stage in stages]
    priority = [0.0] * len(stages)
    for safe_needed, unknown in pending.values():
        # In a deterministic forecast the safe_needed-th easiest venue is
        # pivotal. A bad forecast only affects which test is done first.
        pivot = sorted(rates[i] for i in unknown)[safe_needed - 1]
        for i in unknown:
            coverage[i] += 1
            priority[i] += bonus[i] - abs(rates[i] - pivot)
    return max(range(len(stages)), key=lambda i: (coverage[i], priority[i]))


def tour(items, prices, protected, venues, k, ask, repair):
    """Cancel a single minimum-price set, returning all tied optima."""
    bits = {name: 1 << i for i, name in enumerate(items)}
    full = (1 << len(items)) - 1
    stages = [_Stage(v) for v in venues]
    answers = {0: False}

    def rehearse(batch):
        order = []
        for group in batch:
            mask = 0
            for item in group:
                mask |= bits[item]
            order.append(mask)

        # pending[mask] records the residual quorum and undecided stages.
        pending = {}
        for mask in dict.fromkeys(order):
            if mask in answers:
                continue
            need = k
            unknown = []
            for i, stage in enumerate(stages):
                known = stage.known(mask, full)
                if known is None:
                    unknown.append(i)
                elif not known:
                    need -= 1
            if need <= 0 or need > len(unknown):
                answers[mask] = need > 0
            else:
                pending[mask] = (need, unknown)

        while pending:
            i = _schedule(pending, stages)
            stage = stages[i]
            masks = [mask for mask, (_, unknown) in pending.items() if i in unknown]
            groups = [tuple(x for x in items if bits[x] & mask) for mask in masks]
            result = ask(stage.name, groups)
            for mask, conflict in zip(masks, result, strict=True):
                stage.record(mask, full, conflict)
                need, unknown = pending[mask]
                unknown.remove(i)
                need -= int(not conflict)
                if need <= 0 or need > len(unknown):
                    answers[mask] = need > 0
                    del pending[mask]
                else:
                    pending[mask] = (need, unknown)

        return tuple(answers[mask] for mask in order)

    return repair(items, prices, protected, rehearse)
