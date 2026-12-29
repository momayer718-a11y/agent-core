"""All reachable steady departures, with multiplicity kept separately."""
from collections import Counter
from functools import lru_cache
from itertools import combinations
from math import comb, lcm
from typing import NamedTuple

from fading import fly, moving, omit
from single import render


class Outcome(NamedTuple):
    first: int
    first_new: int
    end: int
    period: int
    slow: int
    slow_cycle: int
    old_active: int
    new_mask: int
    roll: int
    no_new: int
    entry_delete_live: int
    entry_off_live: int
    phase_delete_live: int
    phase_off_live: int
    phase_old_delete_live: int
    strict: int


def subsets(mask):
    s = mask
    while s:
        yield s
        s = (s-1) & mask


@lru_cache(60000)
def drop_old(n, d, phase):
    return int(omit(n, d, phase, 0).life() < 0)


@lru_cache(60000)
def probe(n, d, s, mask):
    a, lanes = s
    deleted = inhibited = 0
    for sub in subsets(mask):
        remain = tuple(z for j, z in enumerate(lanes) if not (sub << 1) & (1 << j))
        deleted += int(fly(n, d, (a, remain)).life() < 0)
        inhibited += int(fly(n, d, s, sub << 1).life() < 0)
    return deleted, inhibited


def assess(n, d, a, kept, idle):
    s = (a, (kept,)+tuple((x, 0) for x in idle))
    u = fly(n, d, s)
    no_new = fly(n, d, (a, (kept,))).life()
    first_new = next((t for t, (_, lanes) in enumerate(u.path)
                      if any(not x for x, b in lanes[1:])), 0)
    c = u.cycle()
    active = [any(lanes[j][0] == 0 for _, lanes in c)
              for j in range(1+len(idle))]
    mask = sum(int(flag) << i for i, flag in enumerate(active[1:]))
    roll = bool(mask) and all(moving(c, j) for j in range(1, len(active))
                              if active[j])
    ed, ei = probe(n, d, s, mask)
    pd = pi = po = 0
    for phase in c:
        v, w = probe(n, d, phase, mask)
        pd += v
        pi += w
        po += drop_old(n, d, phase)
    strict = roll and no_new > 0 and not (ed or ei or pd or pi)
    return Outcome(u.first, first_new, len(u.path), len(c), u.slow(),
                   u.slow_cycle(), int(active[0]), mask, int(roll), no_new,
                   ed, ei, pd, pi, po, int(strict))


def founders(n, d):
    """Under constant top speed only even gaps ever make first contact.
    Test the two active lanes without the inert lanes. They do not interact.
    """
    weight = Counter()
    graph = {}
    eligible = 0
    labelled_period = 0
    for x, y in combinations(range(2, n, 2), 2):
        u = fly(n, d, (d+1, ((x, 0), (y, 0))))
        c = u.cycle()
        if u.slow() or not c or not all(moving(c, j) for j in (0, 1)):
            continue
        eligible += 1
        period = lcm(len(c), n//2)
        if labelled_period and labelled_period != period:
            raise AssertionError("multiple labelled periods")
        labelled_period = period
        states = [(a, tuple(sorted(pair))) for a, pair in c]
        for i, state in enumerate(states):
            # At every old-pair phase, rotating the entire set of odd
            # subsets is a bijection. Count all starts without replay.
            weight[state] += period//len(c)
            nxt = states[(i+1) % len(c)]
            if graph.setdefault(state, nxt) != nxt:
                raise AssertionError("ambiguous transition")
    return eligible, labelled_period, weight, graph


def component(n, graph, s):
    seen = []
    state = s
    while True:
        seen.append(state)
        (a, old), idle = state
        state = graph[a, old], tuple(sorted((x-2) % n for x in idle))
        if state == s:
            return seen
        if len(seen) >= 100000:
            raise RuntimeError("orbit cutoff")


def key(n, d, state, keep):
    (a, old), idle = state
    return (n, d, a, *old[1-keep], *old[keep], *idle, *([0]*(2-len(idle))))


POOL = 'n,d,k,total,other_parity,wrong_history,eligible,period,orbits,departures,weighted'
COLUMNS = 'n,d,a,gone,b_gone,kept,b_kept,x,y'
LOSS = COLUMNS+',weight,'+','.join(Outcome._fields)
ORBIT = COLUMNS+',origins,choices,meet_new,live,strict,strict_fast'


def sweep():
    pool, orbit, small, large = [], [], [], []
    total = 0
    for n in range(6, 41, 2):
        for d in range(1, min(9, n//2)):
            eligible, period, weight, graph = founders(n, d)
            for k in (3, 4):
                cases = comb(n-1, k)
                total += cases
                if total > 5000000:
                    raise RuntimeError("denominator limit")
                idle_count = comb(n//2, k-2)
                parity = comb(n//2-1, 2)*idle_count
                valid = eligible*idle_count
                unvisited = {(s, z) for s in graph
                             for z in combinations(range(1, n, 2), k-2)}
                recovered = count = choices = weighted = 0
                while unvisited:
                    group = component(n, graph, next(iter(unvisited)))
                    unvisited.difference_update(group)
                    origins, rest = divmod(sum(weight[g] for g, _ in group), period)
                    if rest:
                        raise AssertionError("fractional prehistory")
                    recovered += origins
                    count += 1
                    meet = live = strict = fast = 0
                    for s in group:
                        (a, old), idle = s
                        mult = weight[a, old]
                        for keep in (0, 1):
                            r = assess(n, d, a, old[keep], idle)
                            row = (*key(n, d, s, keep), mult, *r)
                            (small if n <= 30 else large).append(row)
                            choices += 1
                            weighted += mult
                            meet += int(bool(r.first_new))
                            live += int(bool(r.period))
                            strict += r.strict
                            fast += int(r.strict and not r.slow_cycle)
                    orbit.append((*key(n, d, min(group), 1), origins,
                                  2*len(group), meet, live, strict, fast))
                if recovered != valid or weighted != 2*valid*period:
                    raise AssertionError((n, d, k, recovered, valid, weighted))
                pool.append((n, d, k, cases, cases-parity, parity-valid,
                             valid, period, count, choices, weighted))
    return [('pool', pool, POOL), ('orbit', sorted(orbit), ORBIT),
            ('loss_low', sorted(small), LOSS), ('loss_high', sorted(large), LOSS)]


if __name__ == '__main__':
    tables = sweep()
    for name, table, header in tables:
        print(name, len(table))
        with open(name+'.csv', 'w', encoding='utf-8', newline='') as f:
            f.write(render(table, header))
    for k in (3, 4):
        data = [Outcome(*row[10:]) for _, table, _ in tables[2:]
                for row in table if bool(row[8]) == (k == 4)]
        print(k, Counter((bool(r.first_new), bool(r.period), bool(r.slow_cycle),
                          r.old_active, r.new_mask.bit_count(), r.strict)
                         for r in data))
