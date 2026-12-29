"""One bead. Time zero is the instant the old drive leaves."""
from collections import Counter
from typing import NamedTuple


class Run(NamedTuple):
    first: int
    skip: int
    end: int
    period: int
    states: list


def follow(n, d, state, brake=True, wind=True):
    # x is the forward gap mod n. ttl and a differ only without winding.
    x, a, b, ttl = state
    path = []
    seen = {}
    first = skip = 0
    for t in range(100001):
        key = (x, a, b, ttl)
        if ttl == 0:
            return Run(first, skip, t, 0, path)
        if key in seen:
            return Run(first, skip, t, t-seen[key], path)
        if t == 100000:
            raise RuntimeError(("cutoff", n, d, state, brake, wind))
        path.append(key)
        seen[key] = t
        delta = int(a > 0) + int(b > 0)
        if x == 1 and delta == 2 and not skip:
            skip = t+1
        x = (x-delta) % n
        a, b, ttl = max(0, a-1), max(0, b-1), ttl-1
        if x == 0:
            first = first or t+1
            ttl = d
            if wind:
                a = d
            if brake:
                b = d


HEADER = ('n,d,gap,first,skip,end,period,cut_min,cut_max,'
          'free_end,free_period,unwound_end,unwound_period')


def rows():
    count = 0
    for n in range(5, 41):
        for d in range(1, min(9, n)):
            for x in range(1, n):
                count += 1
                if count > 5000000:
                    raise RuntimeError("denominator limit")
                initial = (x, d, 0, d)
                u = follow(n, d, initial)
                free = follow(n, d, initial, brake=False)
                unwound = follow(n, d, initial, wind=False)
                cuts = []
                if u.period:
                    for phase in u.states[-u.period:]:
                        v = follow(n, d, phase, brake=False)
                        cuts.append(-1 if v.period else v.end)
                yield (n, d, x, u.first, u.skip, u.end, u.period,
                       min(cuts, default=0), max(cuts, default=0),
                       free.end, free.period, unwound.end, unwound.period)


def render(table, header=HEADER):
    return header + '\n' + ''.join(','.join(map(str, r))+'\n' for r in table)


if __name__ == '__main__':
    data = list(rows())
    print(Counter('miss' if not r[3] else 'skip' if r[4] else 'pass'
                  if r[6] else 'late' for r in data))
    print(len(data), sum(r[6] for r in data), sum(r[7] > 0 for r in data))
    print('control cycles', sum(bool(r[10]) for r in data),
          sum(bool(r[12]) for r in data))
    with open('single.csv', 'w', encoding='utf-8', newline='') as f:
        f.write(render(data))
