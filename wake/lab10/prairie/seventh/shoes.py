"""Separate three support points without changing a single update law."""
from collections import Counter, defaultdict
from itertools import combinations
from typing import NamedTuple

from junction import BED, LIMIT, START, csv_text, lower, movable, save, starts, upper
from cuts import Budget, canonical


class Film(NamedTuple):
    pre: int
    states: tuple
    occupancy: tuple

    def loss(self, pads, start=0):
        for t in range(start, len(self.occupancy)):
            if not self.occupancy[t] & pads:
                return t
        return -1


def film(m, state, budget, policy='U', until15=False):
    """Supply the path conditional on remaining alive. Each geometry consumes
    it only through its first loss. S15 is a finite prefix, never a survival."""
    a, b, c = state
    seen, frames = {}, []
    for t in range(LIMIT + 1):
        if t >= (7 if policy in ('U','S') else 1):
            key = a, b, c
            if not until15 and key in seen:
                budget.log(policy, t)
                return Film(seen[key], tuple(frames), tuple(x[2] for x in frames))
            seen[key] = t
        frames.append((a,b,c))
        if until15 and t == 15:
            budget.log('S15', t)
            return Film(-1, tuple(frames), tuple(x[2] for x in frames))
        if t == LIMIT:
            raise RuntimeError(('unresolved', policy, m, state))
        enabled = not (policy == 'ban' or (policy == 'skip' and t == 0)
                       or (policy == 'S' and t == 6))
        sweep = policy != 'cut' and b == 3
        a, b, _, _, _ = upper(a, b, enabled)
        c, _, _ = lower(c, m, sweep)
    raise AssertionError


def geometry(p):
    if p == BED:
        return 'base'
    if p == 7 * (p & -p):
        return 'continuous'
    return 'split'


def contact(m, occupancy, pads):
    stall, singles = False, 0
    for c in occupancy:
        sole = c & pads
        assert sole
        if sole & (sole - 1) == 0:
            singles |= sole
        if sole & ~movable(c,m):
            stall = True
    return int(stall), int(singles == pads)


def free_count(m, masks, pads):
    # Test each labelled starting phase. No interaction and no initial
    # adjacency means exactly the m rotations, possibly with repeats.
    count = 0
    for x in masks:
        double = x | (x << m)
        if all((double >> j) & pads for j in range(m)):
            count += 1
    return count


def seq(xs):
    return ' '.join(map(str, xs))


def make():
    budget = Budget(3_000_000, 100_000_000)
    results, loops, reverse = [], [], []
    free = {}
    layers, histogram, entrants = defaultdict(Counter), Counter(), Counter()
    seen_solutions = {}
    selected = []
    for m in range(6, 19):
        pads = [(sum(1 << i for i in js), js) for js in combinations(range(2,m), 3)]
        by_k = defaultdict(list)
        for x in starts(m):
            by_k[x.bit_count()].append(x)
        negative = defaultdict(list)
        for k, masks in sorted(by_k.items()):
            for x in masks:
                if (x >> (m-3)) & 1 or not ((x >> (-10 % m)) & 1):
                    continue
                state = START, 0, x
                u = film(m, state, budget)
                s = film(m, state, budget, 'S', True)
                assert (u.occupancy[10] & 3) == 1 and not s.occupancy[9] & 1
                budget.log('placements', 0, 2*len(pads))
                wheel = canonical(u.states[u.pre:])
                seed = wheel[0][2]
                for p, js in pads:
                    tag = geometry(p)
                    row = layers[m,k,tag]
                    du = u.loss(p,7)
                    ds = s.loss(p,7)
                    histogram[m,tag,du,ds] += 1
                    row['n'] += 1
                    row['U_live'] += du < 0
                    row['S_to15'] += ds < 0
                    row['early_U'] += 11 <= du <= 15
                    row['early_S'] += 11 <= ds <= 15
                    if du < 0 and 11 <= ds <= 15:
                        row['entry'] += 1
                        key = (m,p,seed)
                        assert seen_solutions.setdefault(key,wheel) == wheel
                        entrants[key] += 1
                        stall, singles = contact(m, u.occupancy[7:], p)
                        no_shim = int(all(v & p for v in u.occupancy[:7]))
                        selected.append((m,k,x,p,seed,ds,no_shim,stall,singles))
                        row['zero'] += no_shim
                        row['moving'] += 1 - stall
                        row['all_three'] += singles
                    if 11 <= du <= 15 and ds < 0:
                        negative[k,p].append((x,du))
        matching = {(p,seed.bit_count()) for size,p,seed in seen_solutions if size == m}
        for p,k in sorted(matching):
            free[m,k,p] = free_count(m, by_k[k], p)
            for x,du in negative[k,p]:
                s = film(m,(START,0,x),budget,'S')
                ds = s.loss(p,7)
                assert ds < 0 or ds > 15
                reverse.append((m,k,x,p,du,ds))
                layers[m,k,geometry(p)]['reverse_test'] += 1
                layers[m,k,geometry(p)]['reverse_live'] += ds < 0

    assert sum(histogram.values()) == 1_279_818
    flags = {}
    for (m,p,seed), wheel in sorted(seen_solutions.items()):
        k = seed.bit_count()
        stall, three = contact(m, (v[2] for v in wheel), p)
        uses, cut, skip, ban = [], [], [], []
        for j, state in enumerate(wheel):
            cut.append(film(m,state,budget,'cut').loss(p))
            if upper(*state[:2],True)[2]:
                uses.append(j)
                skip.append(film(m,state,budget,'skip').loss(p))
                ban.append(film(m,state,budget,'ban').loss(p))
        assert uses and len(uses)*13 == len(wheel)
        needs = int(-1 not in cut)
        mutual = int(needs and -1 not in ban)
        no_free = int(free[m,k,p] == 0)
        flags[m,p,seed] = needs, mutual, no_free
        loops.append((m,k,p,seed,entrants[m,p,seed],len(wheel),free[m,k,p],stall,three,
                      needs,mutual,seq(uses),seq(cut),seq(skip),seq(ban)))
    for rec in sorted(selected):
        m,k,x,p,seed,ds,zero,stall,three = rec
        needs, mutual, no_free = flags[m,p,seed]
        strong = int(mutual and no_free and three and not stall)
        results.append((*rec, needs, mutual, no_free, strong))
        row = layers[m,k,geometry(p)]
        row['needs'] += needs
        row['mutual'] += mutual
        row['no_free'] += no_free
        row['strong'] += strong
    names = ('n U_live S_to15 early_U early_S entry zero moving all_three needs '
             'mutual no_free strong reverse_test reverse_live')
    return {
        'feet.csv': csv_text('m k shape '+names,
                             ((*key, *(ct[h] for h in names.split())) for key,ct in sorted(layers.items()))),
        'holes.csv': csv_text('m shape dU dS_to15 n',
                              ((*key, n) for key,n in sorted(histogram.items()))),
        'admitted.csv': csv_text('m k mask pads seed dS zero stalled single_each needs mutual no_free strong',
                                 results),
        'phase_tests.csv': csv_text('m k pads seed entries period free stalled single_each needs mutual '
                                    'uses cut skip ban', loops),
        'reverse.csv': csv_text('m k mask pads dU dS',reverse),
        'third_cost.csv': budget.table()}


if __name__ == '__main__':
    save(make)
