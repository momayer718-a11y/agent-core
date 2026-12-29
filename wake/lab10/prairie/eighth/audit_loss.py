"""Closed-form histories and absolute-coordinate counterfactuals."""
from collections import Counter
from functools import lru_cache
from itertools import combinations
from math import comb, lcm

from audit import check, exhaust, table, track

HEAD = 'n,d,a,gone,b_gone,kept,b_kept,x,y'
FULL = HEAD + (',weight,first,first_new,end,period,slow,slow_cycle,old_active,'
               'new_mask,roll,no_new,entry_delete_live,entry_off_live,'
               'phase_delete_live,phase_off_live,phase_old_delete_live,strict')


@lru_cache(60000)
def life(n, d, a, lanes, off=()):
    history, loop, *_ = track(n, d, a, lanes, 'fading', off)
    return -1 if loop else len(history)


@lru_cache(60000)
def cuts(n, d, a, lanes, changed):
    remove = disable = 0
    for k in range(1, len(changed)+1):
        for js in combinations(changed, k):
            remaining = tuple(x for i, x in enumerate(lanes) if i not in js)
            remove += int(life(n, d, a, remaining) == -1)
            disable += int(life(n, d, a, lanes, js) == -1)
    return remove, disable


def outcome(n, d, a, stay, sleepers):
    lanes = (stay,)+tuple((x, 0) for x in sleepers)
    h, c, hits, slow = track(n, d, a, lanes, 'fading')
    entry = len(h)-len(c)
    first = hits[0][0] if hits else 0
    new = next((t for t, i in hits if i), 0)
    ids = {i for t, i in hits if t > entry}
    changed = tuple(sorted(ids-{0}))
    roll = bool(changed) and all(any(not b[i][1] for _, _, b in c) and
                                 any(b[i][1] for _, _, b in c) for i in changed)
    base = life(n, d, a, (stay,))
    check(base != -1, ('one old lane sustained', n, d, a, stay))
    ed, ei = cuts(n, d, a, lanes, changed)
    pd = pi = po = 0
    for deadline, _, b in c:
        x, y = cuts(n, d, deadline, b, changed)
        pd += x
        pi += y
        po += int(life(n, d, deadline, b[1:]) < 0)
    return (first, new, len(h), len(c), len(slow), sum(t >= entry for t in slow),
            int(0 in ids), sum(2**(j-1) for j in changed), int(roll), base,
            ed, ei, pd, pi, po, int(roll and ed+ei+pd+pi == 0))


def arrangements(n, d):
    # t ticks after a hit, closure is 2t+min(t,d). A single
    # continuously moving participant must return in (d,2d].
    p = next((t for t in range(1, 2*d+1) if (2*t+min(t, d)) % n == 0), 0)
    sizes = Counter()
    if p > d:
        for i, j in combinations(range(1, n//2), 2):
            if i <= d and j-i <= d and p-(j-i) <= d:
                sizes[min(j-i, p-j+i)] += 1
    return p, sizes


def by_age(n, d, t):
    return (-(2*t+min(t, d)) % n, max(d-t, 0))


def histories(n, d, k, p, sizes):
    """At a contact, rotate through the two event trains, a ticks apart.
    The only symmetry of their union is an extra half turn when 2a=p.
    """
    for r, pairs in sizes.items():
        length = lcm(p, n//2)
        step = r if r*2 == p else p
        choices = set(combinations(range(1, n, 2), k-2))
        while choices:
            initial = next(iter(choices))
            states = set()
            shifts = set()
            for t in range(length):
                idle = tuple(sorted((x-2*t) % n for x in initial))
                if t % step == 0:
                    shifts.add(idle)
                ages = (t % p, (t-r) % p)
                z, w = sorted(by_age(n, d, j) for j in ages)
                states.add((n, d, d+1-min(ages), *z, *w, *idle, *([0]*(4-k))))
            check(shifts <= choices, (n, d, k, r, initial))
            choices -= shifts
            yield pairs*len(shifts), states


def audit_removal():
    pool = table('pool', 'n,d,k,total,other_parity,wrong_history,eligible,'
                 'period,orbits,departures,weighted')
    orbit = table('orbit', HEAD+',origins,choices,meet_new,live,strict,strict_fast')
    groups, trials = [], []
    stats = {k: Counter() for k in (3, 4)}
    for n in range(6, 41, 2):
        for d in range(1, min(n//2, 9)):
            p, sizes = arrangements(n, d)
            for k in (3, 4):
                total = comb(n-1, k)
                parity = comb(n//2-1, 2)*comb(n//2, k-2)
                valid = sum(sizes.values())*comb(n//2, k-2)
                length = lcm(p, n//2) if valid else 0
                count = starts = departures = weighted = 0
                for origins, states in histories(n, d, k, p, sizes):
                    count += 1
                    starts += origins
                    mult, rest = divmod(origins*length, len(states))
                    check(not rest, (origins, length, states))
                    meet = live = strict = fast = 0
                    for u in states:
                        _, _, a, g, b, h, c, x, y = u
                        for gone, stay in [((g, b), (h, c)), ((h, c), (g, b))]:
                            w = outcome(n, d, a, stay, (x, y) if y else (x,))
                            trials.append((n, d, a, *gone, *stay, x, y, mult, *w))
                            departures += 1
                            weighted += mult
                            meet += int(bool(w[1]))
                            live += int(bool(w[3]))
                            strict += w[-1]
                            fast += int(w[-1] and not w[5])
                    groups.append((*min(states), origins, 2*len(states), meet,
                                   live, strict, fast))
                    stats[k].update(starts=origins, trials=2*len(states),
                                    live=live, strict=strict, fast=fast,
                                    full=int(live == 2*len(states)))
                check(starts == valid, (n, d, k, starts, valid))
                wanted = (n, d, k, total, total-parity, parity-valid, valid,
                          length, count, departures, weighted)
                check(next(pool) == wanted, wanted)
    exhaust(pool)
    for row in sorted(groups):
        check(next(orbit) == row, row)
    exhaust(orbit)
    for name, low in [('loss_low', True), ('loss_high', False)]:
        data = table(name, FULL)
        for row in sorted(z for z in trials if (z[0] <= 30) == low):
            check(next(data) == row, row)
        exhaust(data)
    return stats


if __name__ == '__main__':
    print(audit_removal())
