"""Independent handle timers. A sign says who receives a handle next.
Magnitude one means the handle is available now, two means next tick.
"""
from collections import Counter
from itertools import product
from audit import check, table, lift, rotations


def decode(edges):
    now = ''.join('1' if a == 1 or a < -1 else '0' for a in edges)
    rests = ''.join(str(a-1) if a > 1 else '0' for a in edges)
    return now, rests


def run(w, start, stops):
    events, trail = [], {}
    p = start
    hold = list(stops)
    number = 0
    while hold or p not in trail:
        if not hold:
            trail[p] = len(events)
        served = [i for i in range(len(p)) if p[i-1] == 1 and p[i] == -1]
        if 0 in served:
            if hold and number == hold[0]:
                served.remove(0)
                hold.pop(0)
            else:
                number += 1
        events.append(served)
        q = [a+int(a < -1)-int(a > 1) for a in p]
        for i in served:
            q[i-1] = -w[i]
            q[i] = w[i]
        p = tuple(q)
        check(len(events) < 2_000_000, 'time limit')
    first = trail[p]
    loop = {state for state, t in trail.items() if t >= first}
    return first, events, loop


def assess(w, start, stops, ports=None):
    t, stream, cycle = run(w, start, stops)
    n, length = len(w), len(cycle)
    if ports is not None:
        for e in cycle:
            if e[0] == -1 and e[-1] == 1:
                ports[decode(e)] = e
    s = decode(start)[0]
    k = min(s.count('1'), s.count('0'))
    B = max(w[j-1]+v for j, v in enumerate(w))
    W = sum(w)
    stats = Counter()
    result = []
    extended = stream[:t]+stream[t:]*(2*k+1)
    for i in range(n):
        times = [j for j, v in enumerate(extended) if i in v]
        p = sum(j < t for j in times)
        jumps = [v-u for u, v in zip(times[p:], times[p+1:])]
        check(len(jumps) >= k and min(jumps) >= B, (w, start, i))
        a = [None]*k
        for j, step in enumerate(jumps, p+1):
            old = a[j % k]
            check(old is None or old == step-B, (w, start, i))
            a[j % k] = step-B
        check(sum(a) == max(W-k*B, 0), (w, start, a))
        if W < k*B:
            stats['scaled'] += 1
        result.append(tuple(a))
    check(all(v in rotations(result[0]) for v in result), (w, start))
    check(length == len(stream)-t, start)
    return [t, length, list(result[0]), dict(stats)]


def check_service():
    rows, totals = table('service'), Counter()
    for n in range(3, 8):
        for w in product((1, 2), repeat=n):
            row = next(rows)
            check(list(w) == row['w'] and len(row['starts']) == 2**n-2, w)
            ports = {}
            for i, record in enumerate(row['starts'], 1):
                e = tuple(1 if i & 2**j else -1 for j in reversed(range(n)))
                a = assess(w, e, (), ports)
                check(a == record, (w, i, a, record))
                totals['initial'] += 1
                totals['mean_fails'] += bool(a[-1])
            check(sorted(ports) == [(r[0], r[1]) for r in row['ports']], w)
            for s, r, source, runs, saved in row['ports']:
                k = min(s.count('0'), s.count('1'))
                e = ports[s, r]
                base = tuple(assess(w, e, ())[2])
                B = max(w[i-1]+u for i, u in enumerate(w))
                far = max(w[-1], w[1])+w[0] < B
                check(source == list(base) and len(runs) == 1+2*k, (w, e))
                c = Counter()
                for q, record in enumerate(runs):
                    actual = assess(w, e, (0, q) if q else (0,))
                    check(actual == record, (w, e, q, actual, record))
                    y = tuple(actual[2])
                    one = lift(base, 0)
                    if q:
                        totals['pairs'] += 1
                        both = lift(one, q % k)
                        lost = far and sum(base) > 0 and q < k and sum(base[1:q+1]) == 0
                        c['predicted_loss'] += lost
                        c['two_new'] += y not in rotations(base)
                        for name, z in [('repeat', both), ('single', one), ('rule', one if lost else both)]:
                            c[name+'_miss'] += y != z
                            c[name+'_rhythm'] += y not in rotations(z)
                        check(lost == (both != y), (w, s, q))
                    else:
                        totals['sites'] += 1
                        c['one_miss'] += y != one
                        c['one_new'] += y not in rotations(base)
                check(dict(c) == saved, (w, e, saved, c))
                totals.update(c)
    check(next(rows, None) is None, 'extra service rows')
    print('service', dict(totals), flush=True)


if __name__ == '__main__':
    check_service()
