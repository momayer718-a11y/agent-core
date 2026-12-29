"""Replay all permanent replacements. Reroot at the missed encounter."""
from collections import Counter
from itertools import combinations
from math import comb

from ring import (bits, coast, compare, drop, fire, old_states, participants,
                  run, write)

POOL = 'n,d,initial,admitted,choices,permanent,phase_ticks,occasions'
SOURCE = 'n,d,a,gone,bg,kept,bk,x,y,start,period,occasions'
FIELDS = 'n,d,a,A,bA,C,bC,D,bD'
MISS = (FIELDS+',weight,base_period,life,period,start,kind,offset,A_hits,'
        'A_in_cycle,no_A,A_free,A_once,drop_phase_live,strict,'
        'brake_only_life,brake_only_kind,drive_only_life,drive_only_kind')


def evaluate(key, weight):
    n, d, a, x, b, y, c, z, h = key
    s = a, ((x, b), (y, c), (z, h))
    assert bits(s) == 2
    normal = run(n, d, fire(d, s))
    assert normal.period and normal.start == 0 and participants(normal.cycle) == 6
    miss = run(n, d, s)
    kind, offset = compare(normal, miss)
    no_A = run(n, d, drop(s, 1)).life
    free = run(n, d, s, free=1).life
    hits = [i for i, state in enumerate(miss.path) if bits(state) & 1]
    once = miss.life
    if hits:
        t = hits[0]
        after = run(n, d, drop(miss.path[t], 1))
        once = -1 if after.period else t+after.life
    uses = sum(bool(bits(state) & 1) for state in miss.cycle)
    live = sum(run(n, d, drop(state, 1)).period > 0 for state in miss.cycle)
    strict = int(uses > 0 and no_A > 0 and not live)
    brake = run(n, d, fire(d, s, no_drive=2))
    drive = run(n, d, fire(d, s, no_brake=2))
    return (*key, weight, normal.period, miss.life, miss.period, miss.start,
            kind, offset, len(hits), uses, no_A, free, once, live, strict,
            brake.life, compare(normal, brake)[0],
            drive.life, compare(normal, drive)[0])


def sweep():
    pool, sources, occasions = [], [], Counter()
    for n in range(6, 41, 2):
        for d in range(1, min(n//2, 9)):
            initial, states = old_states(n, d, 2)
            choices = good = ticks = count = 0
            for a, old in states:
                for k in range(2):
                    kept, gone = old[k], old[1-k]
                    for x, y in combinations(range(1, n, 2), 2):
                        choices += 1
                        s = (a, (kept, (x, 0), (y, 0)))
                        u = run(n, d, s)
                        if not u.period:
                            continue
                        good += 1
                        cycle = u.cycle
                        ticks += len(cycle)
                        assert participants(cycle) == 6
                        events = 0
                        for i, phase in enumerate(cycle):
                            event = bits(phase)
                            if event:
                                assert event in (2, 4)
                                j = 1 if event == 2 else 2
                                pre, lanes = coast(n, cycle[i-1])
                                assert fire(d, (pre, lanes)) == phase
                                key = (n, d, pre, *lanes[0], *lanes[j], *lanes[3-j])
                                occasions[key] += 1
                                events += 1
                        sources.append((n, d, a, *gone, *kept, x, y,
                                        u.start, u.period, events))
                        count += events
            pool.append((n, d, comb(n-1, 4), initial*comb(n//2, 2),
                         choices, good, ticks, count))
    assert (sum(r[4] for r in pool), len(sources)) == (62898, 3160)
    assert sum(r[2] for r in pool) < 5000000 and len(occasions) < 5000000
    rows = [evaluate(k, w) for k, w in sorted(occasions.items())]
    return [('pool', POOL, pool), ('source', SOURCE, sorted(sources)),
            ('miss', MISS, rows)]


if __name__ == '__main__':
    tables = sweep()
    write(tables)
    rows = tables[-1][2]
    print('totals', [sum(v) for v in list(zip(*tables[0][2]))[2:]])
    print('results', Counter((r[14], r[16], r[17], r[18] < 0, r[19] < 0,
                             r[20] < 0, r[22], r[24], r[26]) for r in rows))
    print('weighted', Counter({j: sum(r[9] for r in rows if r[14] == j)
                              for j in range(5)}))
