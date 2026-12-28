"""Exact consequences of replacing one set of dry marks with all equal-size sets.

There is no random sampling and no player. Counts are over interventions on
the host's input, not over the set of short legal programs.
"""
from collections import Counter
from dataclasses import dataclass
from fractions import Fraction as F
from math import comb
from statistics import mean

from loam.surface import require
from . import review as r
from . import tail


def choose(n, k):
    return comb(n, k) if 0 <= k <= n else 0


def distribution(order, fixed, zone, k, source, need=18):
    """Count first-eligible harvests by their overlap with source.

    Each assignment blocks fixed and k of zone. Sweep the order, branching only
    at zone cells. Once the quota is full, all remaining assignments share the
    same overlap, so count their binomial multiplicity and stop that path.
    """
    board = set(order)
    n = len(zone)
    require(len(board) == len(order) and not (fixed & zone)
            and (fixed | zone | source) <= board, 'invalid board or partition')
    require(0 <= k <= n and 1 <= need <= len(order)-len(fixed)-k, 'invalid capacity')
    # (variable blocks used, fruit count, fruit inside source) -> multiplicity
    states = {(0, 0, 0): 1}
    answer = Counter()
    left = n
    for p in order:
        if not states:
            break
        if p in fixed:
            continue
        variable = p in zone
        left -= int(variable)
        new = Counter()
        for (used, total, inside), count in states.items():
            if variable and used < k:
                new[used+1, total, inside] += count
            if k-used > left:
                continue
            hits = inside + int(p in source)
            if total+1 == need:
                answer[hits] += count * choose(left, k-used)
            else:
                new[used, total+1, hits] += count
        states = new
    require(not states and sum(answer.values()) == comb(n, k), 'lost assignments')
    return dict(sorted(answer.items()))


def marginals(order, fixed, zone, k, need=18):
    """Independent direct count of the assignments in which each point fruits."""
    counts = {}
    variable = permanent = 0
    for p in order:
        if p in fixed:
            counts[p] = 0
            continue
        # j blocks in the earlier variable positions. The current position
        # must remain unblocked. Fewer than need prior cells may be eligible.
        lower = max(0, variable+permanent-need+1)
        after = len(zone)-variable-int(p in zone)
        counts[p] = sum(comb(variable, j) * choose(after, k-j)
                        for j in range(lower, min(k, variable)+1))
        if p in zone:
            variable += 1
        else:
            permanent += 1
    require(sum(counts.values()) == need*comb(len(zone), k), 'marginal total')
    return counts


@dataclass(frozen=True)
class Step:
    name: str
    following: str
    fee: int
    k: int
    actual: int
    counts: dict
    variable_positions: int

    @property
    def average(self):
        return F(sum(a*n for a, n in self.counts.items()), sum(self.counts.values()))

    @property
    def delta(self):
        return self.actual - self.average


def evaluate(h, s, g):
    require(g in (1, 2, 3), 'only observed successors')
    a = r.picks(h[r.key(s, 'D', 0)])
    name = r.key(s, 'D', g)
    following = r.key(s, 'D', g+1)
    v, w = h[name], h[following]
    y, f, after = r.picks(v), r.fruits(v), r.fruits(w)
    z = tail.guaranteed(s, g)
    require(not z & f and len(y) <= 50 and len(z) == 32
            and w['case']['parent'] == name and r.crop(w, y) == after, 'wrong handoff')
    fixed, k = y-z, len(y & z)
    order = tail.weather(s, g + 1)
    hist = distribution(order, fixed, z, k, a)
    m = marginals(order, fixed, z, k)
    total = comb(len(z), k)
    actual = len(after & a)
    require(actual in hist and sum(m[p] for p in a) == sum(t*n for t, n in hist.items()),
            'incorrect observed or expected overlap')
    require(all((m[p] > 0 if p in after else m[p] < total) for p in order),
            'observed crop outside support')
    return Step(name, following, v['view']['cost'], k, actual, hist,
                sum(0 < n < total for n in m.values()))


def steps(h):
    return [evaluate(h, s, g) for s in r.SEEDS for g in (1, 2, 3)]


def summary(items, g):
    group = [t for t in items if int(t.name[-1]) == g]
    return (len(group), sum(t.k > 0 for t in group),
            sum(t.variable_positions > 0 for t in group), sum(len(t.counts) > 1 for t in group),
            mean(t.actual for t in group), mean(t.average for t in group),
            mean(t.delta for t in group), tail.signs([t.delta for t in group]))


if __name__ == '__main__':
    items = steps(r.book.replay())
    for g in (1, 2, 3):
        print(g, [round(float(x), 5) if isinstance(x, F) else x for x in summary(items, g)])
        for t in sorted((u for u in items if int(u.name[-1]) == g), key=lambda t: t.delta)[::31]:
            print(t)
