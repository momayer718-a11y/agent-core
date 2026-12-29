"""Independent slot audit. Number slots by their next use modulo n.
Nobody in the queue mechanism sees this numbering.
"""
from collections import Counter
from csv import reader
from itertools import combinations
from pathlib import Path


ROOT = Path(__file__).resolve().parent


def check(value, detail):
    if not value:
        raise AssertionError(detail)


def rows(name):
    with (ROOT/(name+'.csv')).open(encoding='ascii') as f:
        it = reader(f)
        next(it)
        yield from it


def bits(n, value):
    return f'{value:0{n}b}'


def masks(n):
    return [sum(1 << (n-j-1) for j in js)
            for k in range(1, n) for js in reversed(list(combinations(range(n), k)))]


def examine(n, tape, order, d, rule):
    # Bit n-1 is the launch at time 0. Slots that have fallen into
    # the hook are provisionally left where they came from.
    w, h, p = order, 0, 0
    states = {}
    misses = []
    for t in range(100001):
        key = (w*n+h)*n+p
        if key in states:
            i = states[key]
            lost = len(misses)-states[key][1]
            first = i[0]
            clean = -1 if lost else (misses[-1]+1 if misses else 0)
            return first, t-first, lost, clean
        states[key] = t, len(misses)
        q = n-1-p
        err = ((w ^ tape) >> q) & 1
        if err:
            misses.append(t)
        if h:
            prev = (q+h) % n
            opposite = ((w >> prev) ^ (w >> q)) & 1
            if opposite:
                w ^= (1 << q) | (1 << prev)
                h = 0
            elif h == d:
                h = 0
            else:
                h += 1
        elif (rule == 'empty' and err or rule == 'full' and not err or
              rule == 'all'):
            h = 1
        p = (p+1) % n
    raise RuntimeError(('cutoff', n, tape, order, d, rule))


def audit():
    low, high, inv, totals, singles = map(rows, ('shallow','deep','inverted',
                                                 'capacity','single'))
    count = trials = 0
    for n in range(3, 10):
        initial = rows('hook'+str(n))
        levels = [*range(1, n), 'all', 'full']
        stats = {k: [0]*10+[-1] for k in levels}
        shallow = Counter()
        for src in masks(n):
            for seed in masks(n):
                if seed.bit_count() != src.bit_count():
                    continue
                phase = bits(n, src) in bits(n, seed)*2
                err = (src ^ seed).bit_count()
                prev = None
                main, other = [], []
                for k in levels:
                    cap = k if type(k) is int else n-1
                    rule = 'empty' if type(k) is int else k
                    a, period, lost, clean = examine(n, src, seed, cap, rule)
                    trials += 1
                    v = stats[k]
                    indicators = (True, not lost, err > 0 and not lost,
                                  not phase and not lost,
                                  prev is not None and prev[2] > 0 and not lost,
                                  prev is not None and not prev[2] and lost > 0,
                                  prev is not None and 0 <= prev[3] < clean,
                                  n*lost > err*period)
                    for j, flag in enumerate(indicators):
                        v[j] += flag
                    v[8:] = max(v[8], a), max(v[9], period), max(v[10], clean)
                    if type(k) is int:
                        prev = a, period, lost, clean
                        main.extend(prev)
                    else:
                        other.extend((a, period, lost, clean))
                        prev = None
                    if k == n-1:
                        prev = None
                    if k == 1:
                        shallow['initial'] += not err
                        shallow['partial'] += 0 < n*lost < period*err
                        shallow['stuck'] += 0 < n*lost == period*err
                index = [n, src, seed]
                main.extend(['']*(32-len(main)))
                for f, vals in ((low, main[:16]), (high, main[16:]), (inv, other)):
                    check(next(f) == list(map(str, index+vals)), index)
                blind = examine(n, src, seed, 1, 'all')
                shallow['blind'] += not blind[2]
                trial = [n, bits(n, src), bits(n, seed), err, int(phase),
                         *main[:4], 0, n, err, *blind[:3],
                         0 if not main[2] else -1, err if not main[2] else -1,
                         int(not phase and not main[2])]
                check(next(initial) == list(map(str, trial)), trial)
                count += 1
        check(next(initial, None) is None, n)
        for k in levels:
            expected = [n, k if type(k) is int else n-1,
                        'empty' if type(k) is int else k, *stats[k]]
            check(next(totals) == list(map(str, expected)), expected)
        v = stats[1]
        check(list(map(int, next(singles))) ==
              [n, v[0], shallow['initial'], v[2], v[3], shallow['blind'],
               shallow['partial'], shallow['stuck'], *v[7:]], n)
    for it in (low, high, inv, totals, singles):
        check(next(it, None) is None, 'unexpected extra row')
    return count, trials


if __name__ == '__main__':
    print(audit())
