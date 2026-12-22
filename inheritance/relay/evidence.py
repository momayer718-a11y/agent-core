"""Tour contract and a finite, transcript-only optimality checker.

A bit at position S in a family means the set of retained shows S is included.
No fixture, data owner or candidate solver is available to this checker.
"""

from dataclasses import dataclass
from functools import lru_cache

from invention.trial import proposal


@dataclass(frozen=True)
class Goal:
    items: tuple[str, ...]
    values: tuple[int, ...]
    protected: int
    venues: tuple[str, ...]
    k: int

    def __post_init__(self):
        for names in (self.items, self.venues):
            if (
                type(names) is not tuple
                or any(type(x) is not str or not x for x in names)
                or len(names) != len(set(names))
            ):
                raise ValueError("identifiers")
        if (
            type(self.values) is not tuple
            or len(self.values) != len(self.items)
            or any(type(x) is not int or x <= 0 for x in self.values)
            or type(self.k) is not int
            or not 1 <= self.k <= len(self.venues)
            or type(self.protected) is not int
            or not 0 <= self.protected <= self.full
        ):
            raise ValueError("invalid terms")

    @property
    def full(self):
        return (1 << len(self.items)) - 1

    @property
    def index(self):
        return {name: 1 << i for i, name in enumerate(self.items)}

    def names(self, mask):
        return tuple(x for i, x in enumerate(self.items) if (1 << i) & mask)

    def inputs(self):
        return (
            self.items,
            dict(zip(self.items, self.values, strict=True)),
            frozenset(self.names(self.protected)),
            self.venues,
            self.k,
        )

    def normalize(self, answer):
        result = proposal(answer, self.index)
        if len(set(result)) != len(result) or any(m & self.protected for m in result):
            raise ValueError("invalid cancellation")
        return result


@lru_cache(maxsize=20)
def _space(n):
    all_sets = (1 << (1 << n)) - 1
    # Periodic runs of 2**i ones and zeros mark membership of show i.
    contains = tuple(all_sets // ((1 << (1 << i)) + 1) << (1 << i) for i in range(n))
    return all_sets, contains


@lru_cache(maxsize=32768)
def _up(n, required):
    family, contains = _space(n)
    while required:
        bit = required & -required
        family &= contains[bit.bit_length() - 1]
        required ^= bit
    return family


@lru_cache(maxsize=32768)
def _down(n, allowed):
    family, contains = _space(n)
    forbidden = ((1 << n) - 1) ^ allowed
    while forbidden:
        bit = forbidden & -forbidden
        family &= ~contains[bit.bit_length() - 1]
        forbidden ^= bit
    return family


def _quorum(regions, k, domain):
    counts = [domain] + [0] * k
    for region in regions:
        for j in range(k, 0, -1):
            counts[j] |= counts[j - 1] & region
    return counts[k]


def coverage(goal, rows):
    """Return necessarily and possibly playable families, or None on inconsistent observations."""
    n = len(goal.items)
    if n > 14:
        raise OverflowError("finite checker bound")
    domain = _up(n, goal.protected)
    good = dict.fromkeys(goal.venues, 1)  # empty is playable everywhere
    bad = dict.fromkeys(goal.venues, 0)
    for v, q, conflicts in rows:
        if (
            v not in good
            or type(q) is not int
            or not 0 <= q <= goal.full
            or type(conflicts) is not bool
        ):
            raise ValueError("invalid receipt")
        if conflicts:
            bad[v] |= _up(n, q)
        else:
            good[v] |= _down(n, q)
    if any(good[v] & bad[v] for v in good):
        return None
    return (
        _quorum(good.values(), goal.k, domain),
        _quorum((~x for x in bad.values()), goal.k, domain),
    )


@lru_cache(maxsize=256)
def _by_loss(values):
    costs = [0]
    for price in values:
        costs.extend([v + price for v in costs])
    return tuple(costs)


@dataclass(frozen=True)
class Decision:
    state: str
    plans: tuple[int, ...] = ()
    gap: int | None = None


def infer(goal, rows, *, monotone=True):
    """Every completion agrees iff every cheapest still-possible plan is guaranteed."""
    if not monotone:
        return Decision("unsupported")
    if len(goal.items) > 14:
        return Decision("limit")
    regions = coverage(goal, rows)
    if regions is None:
        return Decision("inconsistent")
    certain, possible = regions
    if not possible:
        return Decision("proved")  # proved no admissible plan
    prices = _by_loss(goal.values)
    loss = sum(goal.values) + 1
    winners = []
    while possible:
        top = 1 << (possible.bit_length() - 1)
        kept = top.bit_length() - 1
        possible ^= top
        removed = goal.full ^ kept
        if prices[removed] < loss:
            loss = prices[removed]
            winners.clear()
        if prices[removed] == loss:
            winners.append(removed)
    for removed in winners:
        kept = goal.full ^ removed
        if not (certain >> kept) & 1:
            return Decision("unknown", gap=kept)
    return Decision("proved", tuple(winners))


def judge(goal, rows, proposed, *, monotone=True):
    result = infer(goal, rows, monotone=monotone)
    if result.state == "proved" and result.plans != proposed:
        return "wrong"
    return result.state
