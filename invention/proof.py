"""An acceptance rule that has no access to the hidden schedule or solver.

A transcript can justify the answer only if every monotone completion that
agrees with it has the same minimal failing sets. The empty rehearsal works.
"""

from dataclasses import dataclass


def included(x, y):
    return x & y == x


def members(x):
    while x:
        i = x & -x
        yield i
        x -= i


class FrontierLimit(Exception):
    """Bound the verifier separately from the number of physical probes."""


def maximal_safe(full, proposed, *, cap=32768):
    # Consider each putative obstruction in turn. A still-conflicting set
    # must omit at least one member. Suppress dominated smaller candidates.
    frontier = {full}
    for obstacle in sorted(proposed, key=lambda x: (x.bit_count(), x)):
        hits = {q for q in frontier if included(obstacle, q)}
        keep = frontier - hits
        if len(hits) * obstacle.bit_count() + len(keep) > cap:
            raise FrontierLimit
        additions = {q ^ bit for q in hits for bit in members(obstacle)}
        for size in sorted({v.bit_count() for v in additions}, reverse=True):
            bigger = [q for q in keep if q.bit_count() > size]
            for v in additions:
                if v.bit_count() == size and not any(included(v, q) for q in bigger):
                    keep.add(v)
        frontier = keep
    return tuple(sorted(frontier))


@dataclass(frozen=True)
class Verdict:
    state: str
    reason: str
    gap: int | None = None


def check(full, proposed, transcript, *, monotone=True):
    """What follows from the observations alone? A gap never includes its label."""
    if not monotone:
        return Verdict("unknown", "no-monotonicity")
    if any(type(x) is not int or x <= 0 or not included(x, full) for x in proposed):
        return Verdict("reject", "invalid-proposal")
    if len(set(proposed)) != len(proposed):
        return Verdict("reject", "duplicate-claim")
    if any(a != b and included(a, b) for a in proposed for b in proposed):
        return Verdict("reject", "nonminimal")
    positive = set()
    negative = {0}
    for q, outcome in transcript:
        if (
            type(q) is not int
            or q < 0
            or not included(q, full)
            or type(outcome) is not bool
        ):
            return Verdict("reject", "invalid-receipt")
        (positive if outcome else negative).add(q)
    if any(included(p, s) for p in positive for s in negative):
        return Verdict("unknown", "inconsistent-observations")
    # If any receipt already refutes the proposal, report that contradiction.
    for q in sorted(positive):
        if not any(included(edge, q) for edge in proposed):
            return Verdict("reject", "missed-conflict", q)
    for edge in proposed:
        if any(included(edge, s) for s in negative):
            return Verdict("reject", "false-conflict", edge)
    for edge in proposed:
        if edge not in positive:
            return Verdict("unknown", "missing-positive", edge)
    # Any hypothesized safe set is contained in one of these frontier sets.
    # A larger observed safe set crossing the frontier contradicts a proposal.
    try:
        frontier = maximal_safe(full, proposed)
    except FrontierLimit:
        return Verdict("unknown", "verifier-limit")
    for q in frontier:
        if q not in negative:
            return Verdict("unknown", "missing-negative", q)
    return Verdict("verified", "full-coverage")
