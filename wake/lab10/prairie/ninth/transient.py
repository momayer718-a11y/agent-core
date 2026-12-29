"""Fifth experiment. Only the transient duration changes across conditions."""
from collections import Counter
from motion import (F, FAULT, N, POOL, challenge, initial, initial_check,
                    intervals, lifetime, q, third_contact, walk)
from ring import write

HEADER = ('lambda,'+FAULT+',tie,deadline,paired,same_gap_set,same_order,'
          'late_D,late_Y,late_D_cast,late_Y_cast,interior')


def post(x, y, length, u, result):
    i, j, k = q(x), q(y), q(length)
    z = y-x
    first, second, miss, ttl, lag, life, cast, period, short, long = result[:10]
    pre = third_contact(initial(x, y), length)[1]
    restored = (pre[0], (*pre[1][:2], (N-2*y, 0, 0)))
    paired = int(x+y < N/2)
    if paired:
        other = third_contact(initial(x, y+x), length)[1]
        assert other == restored
    trial = walk(pre, length)
    tie = int(cast == 7)
    deadline = int(trial.period() > 0 and
                   any(a == 8 and t > 0 and t == pre[0] for t, (a, _), _ in trial.path))
    order = equal = lateD = lateY = typeD = typeY = interior = -2
    if result[-1]:
        equal = int(intervals(u) == intervals(trial))
        c = trial.loop()
        cuts = {}
        assert c and all(a > 2 for _, (a, _), _ in c)
        for idx, (t, (a, balls), _) in enumerate(c):
            hit = c[idx-1][2]
            if hit:
                assert hit in (1, 4)
                assert balls[1][1] == 0
                cuts[hit] = walk((a, balls[:2]), length)
        lateD, lateY = [lifetime(cuts[b]) for b in (1, 4)]
        typeD, typeY = [cuts[b].cast() for b in (1, 4)]
        order = int(after_D(u) == after_D(trial))
        interior = int(x < 2 and not deadline and z < 1 and 0 < length < 1)
    return (k, i, j, *result, tie, deadline, paired, equal, order, lateD,
            lateY, typeD, typeY, interior)


def after_D(route):
    c = route.loop()
    i, = [j for j in range(len(c)) if c[j-1][2] == 1]
    for k in range(len(c)):
        j = (i+k) % len(c)
        if c[j][2]:
            t = c[j+1][0] if j+1 < len(c) else route.end
            return (t-c[i][0]) % route.period()
    raise ValueError('no hit')


def sweep():
    seeds, fault = [], []
    for k in range(5):
        for i in range(1, 18):
            for j in range(i+1, 18):
                x, y, length = F(i, 4), F(j, 4), F(k, 4)
                u, good = initial_check(x, y, length)
                seeds.append((k, i, j, lifetime(u), u.cast(), q(u.period()),
                              *intervals(u), int(good)))
                if good:
                    result = challenge(x, y, length)
                    fault.append(post(x, y, length, u, result))
    return [('brakes', 'lambda,'+POOL, seeds), ('repair', HEADER, fault)]


if __name__ == '__main__':
    tables = sweep()
    write(tables)
    rows = tables[1][2]
    print(HEADER)
    print('cases', Counter((r[0], r[9], r[19]) for r in rows))
    print('strict', Counter((r[25] < 0, r[26] < 0, r[23], r[24]) for r in rows if r[19]))
    print('errors', sum(r[19] != (i+k > 8 and j-i <= 8 and j > 8)
                        for r in rows for k, i, j in [r[:3]]))
