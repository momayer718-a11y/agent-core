"""Three former helpers, two successors, one permanent loss and one miss."""
from collections import Counter
from functools import lru_cache
from itertools import combinations
from math import comb

from ring import (bits, coast, compare, drop, fire, old_states, participants,
                  run, write)

INSTALL = ('n,d,initial,admitted,choices,failed,slow_cycle,other_cast,'
           'joint,parked,unneeded,selected,phase_ticks,occasions')
STATE = 'n,d,a,A,bA,E,bE,C,bC,D,bD'
POST = ('weight,base_period,life,start,period,kind,offset,slow,slow_cycle,'
        'cast,mobile,entry_A,entry_E,entry_both,entry_free,phase_A,phase_E,'
        'phase_both,phase_free,phase_no_CD,strict,brake_only,drive_only')
RECORD = STATE+','+POST
CHOSEN = 'n,d,a,gone,bg,L,bL,R,bR,x,y,start,period,occasions'


def walks(cycle, j):
    return {b[j][1] > 0 for _, b in cycle} == {False, True}


def gate(n, d, departure, u):
    c = u.cycle
    if not c:
        return 0
    if any(a == 1 for a, _ in c):
        return 1
    if participants(c) != 12:
        return 2
    hits = [bits(s) for s in c if bits(s)]
    if any(x == 12 or x == hits[i-1] for i, x in enumerate(hits)):
        return 3
    if not (walks(c, 2) and walks(c, 3)):
        return 4
    if run(n, d, drop(departure, 12)).period:
        return 5
    return 6


def entries(n, d, cycle):
    for i, state in enumerate(cycle):
        if not bits(state):
            continue
        a, lanes = coast(n, cycle[i-1])
        assert fire(d, (a, lanes)) == state
        j = 2 if bits(state) == 4 else 3
        left, right = sorted(lanes[:2])
        yield n, d, a, *left, *right, *lanes[j], *lanes[5-j]


def decode(key):
    n, d, a, *v = key
    return n, d, (a, tuple(zip(v[::2], v[1::2])))


@lru_cache(60000)
def tests(n, d, state):
    lose = [run(n, d, drop(state, mask)).life for mask in (1, 2, 3)]
    return (*lose, run(n, d, state, free=3).life)


def evaluate(key, weight):
    n, d, state = decode(key)
    assert bits(state) == 4
    base = run(n, d, fire(d, state))
    assert not base.start and base.period and participants(base.cycle) == 12
    u = run(n, d, state)
    c = u.cycle
    kind, offset = compare(base, u)
    mobile = int(walks(c, 0) and walks(c, 1))
    cast = participants(c)
    entry = tests(n, d, state)
    live = [0]*5
    for phase in c:
        for j, life in enumerate(tests(n, d, phase)):
            live[j] += int(life < 0)
        live[4] += int(bool(run(n, d, drop(phase, 12)).period))
    strict = int(cast == 3 and mobile and min(entry[:3]) > 0 and not any(live[:3]))
    brake = run(n, d, fire(d, state, no_drive=4))
    drive = run(n, d, fire(d, state, no_brake=4))
    return (*key, weight, base.period, u.life, u.start, u.period, kind, offset,
            sum(a == 1 for a, _ in u.path), sum(a == 1 for a, _ in c),
            cast, mobile, *entry, *live, strict,
            compare(base, brake)[0], compare(base, drive)[0])


def sweep():
    totals, sources = [], []
    counts = Counter()
    for n in range(6, 29, 2):
        for d in range(1, min(9, n//2)):
            valid, old = old_states(n, d, 3)
            cases = Counter()
            times = events = 0
            for a, triple in old:
                for gone in sorted(set(triple)):
                    pair = list(triple)
                    pair.remove(gone)
                    for x, y in combinations(range(1, n, 2), 2):
                        s = (a, (*pair, (x, 0), (y, 0)))
                        u = run(n, d, s)
                        test = gate(n, d, s, u)
                        cases[test] += 1
                        if test == 6:
                            keys = list(entries(n, d, u.cycle))
                            counts.update(keys)
                            times += u.period
                            events += len(keys)
                            sources.append((n, d, a, *gone, *pair[0], *pair[1],
                                            x, y, u.start, u.period, len(keys)))
            totals.append((n, d, comb(n-1, 5), valid*comb(n//2, 2),
                           sum(cases.values()), *(cases[i] for i in range(7)),
                           times, events))
            if sum(r[4] for r in totals) > 5000000 or len(counts) > 5000000:
                raise RuntimeError(('denominator limit', n, d))
    rows = [evaluate(key, w) for key, w in sorted(counts.items())]
    return [('install', INSTALL, totals), ('chosen', CHOSEN, sorted(sources)),
            ('reroute', RECORD, rows)]


if __name__ == '__main__':
    tables = sweep()
    write(tables)
    data = tables[-1][2]
    print([sum(z) for z in list(zip(*tables[0][2]))[2:]])
    print(Counter((r[16], r[19], r[20], r[31]) for r in data))
    print('strict', Counter(r[:2] for r in data if r[31]))
    print('control', Counter((r[32], r[33]) for r in data))
