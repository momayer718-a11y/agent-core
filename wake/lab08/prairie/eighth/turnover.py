"""Matched canals. Each day an eligible job is available with probability 6/7."""
from decimal import Decimal, localcontext
from fractions import Fraction as Q

from census import table

P, U = Q(1, 7), Q(6, 7)
SIZES = (*range(2, 33), 64, 128, 256, 512, 1024)


def listings(m, gain):
    n = 4*m+3
    result = [(0, 0)]*(n+3)
    jobs = []
    for i in range(m):
        jobs.extend([((4*i+1,), 2), ((4*i+3,), 2)])
    jobs += [((4*m, 4*m+1), 3), ((n,), 2)]
    jobs.extend(((4*i,), gain if i == m-1 else 1) for i in range(1, m))
    for j, (sites, s) in enumerate(jobs):
        for x in sites:
            assert not result[x][0]
            result[x] = (1 << j, s)
    assert len(jobs) == 3*m+1
    return result


def trace(n, jobs, absent):
    path = []
    seen = 0
    x = n
    while x and not (seen >> x & 1):
        seen |= 1 << x
        path.append(x)
        bit, s = jobs[x]
        x = x+s if bit and not bit & absent else max(0, x-4)
    path.append(x)
    return path


def interventions():
    rows = []
    for m in range(2, 7):
        n = 4*m+3
        a, b = listings(m, 1), listings(m, 2)
        total = 1 << (3*m+1)
        alive = 0
        least = 3*m+1
        for z in range(total):
            path = trace(n, a, z)
            assert path == trace(n, b, z) and n-7 not in path
            if path[-1]:
                alive += 1
            else:
                least = min(least, z.bit_count())
                assert all(z & (3 << (2*i)) for i in range(m+1))
        assert least == m+1
        rows.append((m, n, 3*m+1, total, alive, total-alive, least))
    return 'm,N,roles,compared,alive,dead,K\n' + table(rows)


def check_groups(m, gain):
    n = 4*m+3
    jobs = listings(m, gain)
    groups = [3 << (2*m)]
    if gain == 1:
        groups += [(3 << (2*i)) | (1 << (2*m+1+i)) for i in range(1, m)]
    covered = 0
    for group in groups:
        assert not group & covered
        covered |= group
        reached = set()
        stack = [n]
        while stack:
            x = stack.pop()
            assert x > 0
            if x in reached:
                continue
            reached.add(x)
            bit, s = jobs[x]
            if bit:
                stack.append(x+s)
            if not bit & group:
                stack.append(x-4)
    # Allow absence only at the second common site and at lower multiples of 4.
    x, gone, visited = n, 0, set()
    while x > 0:
        assert x not in visited
        visited.add(x)
        bit, s = jobs[x]
        if x == 4*m or (gain == 1 and x % 4 == 0 and x < 4*m):
            gone |= bit
            x -= 4
        else:
            x = x+s if bit else x-4
    assert gone.bit_count() == len(groups) == (m if gain == 1 else 1)


def lower(k):
    a, b = Q(1, 2**k), Q(1, (-3)**k)
    return (4*a+b)/5, (a-b)/5


def excursion(m, gain):
    # Each triple is (loss probability, days, boat count) until zero or
    # the next arrival at the upper double site's higher level.
    H = 2*m+1
    h = 2*H-1
    n = h+2
    r, v = lower(H)
    values = {0: (Q(1), Q(0), Q(0)), h: (Q(0), Q(0), Q(0))}
    for k in range(1, H):
        a, b = lower(k)
        loss = (a-r)/(1-r)
        over = b-(1-loss)*v
        days = (H*(1-loss)-over-k)/(1-3*P)
        values[2*k-1] = (loss, days, U*days)

    def step(x, s=0):
        a, b, c = values[max(0, x-4)]
        if s == 0:
            return a, b+1, c
        y, z, w = values[x+s]
        return P*a+U*y, 1+P*b+U*z, P*c+U*(w+1)

    for x in range(2, n, 4):
        values[x] = step(x)
    for x in range(4, h-1, 4):
        values[x] = step(x, gain if x == h-5 else 1)
    values[n+2] = step(n+2)
    values[n] = step(n, 2)
    values[h-1] = step(h-1, 3)
    values[n+1] = step(n+1)
    cycle_loss, cycle_days, cycle_boats = step(h, 3)
    assert 0 < cycle_loss <= 1
    cycle_days /= cycle_loss
    cycle_boats /= cycle_loss
    return [(t+(1-f)*cycle_days, u+(1-f)*cycle_boats)
            for f, t, u in (values[x] for x in range(n+3))]


def residual(m, gain, values):
    # Substitute at every state, including sites unreachable under full attendance.
    assert values[0] == (0, 0)
    for x, (bit, s) in enumerate(listings(m, gain)):
        if not x:
            continue
        low = values[max(0, x-4)]
        t, u = values[x]
        if not bit:
            assert (t, u) == (low[0]+1, low[1])
        else:
            high = values[x+s]
            assert 7*t == 7 + low[0] + 6*high[0]
            assert 7*u == 6 + low[1] + 6*high[1]


def matrix(m, gain):
    # Independently encode each water level as a row, with two right hand sides.
    n = 4*m+3
    size = n+2
    a = [[Q(0)]*(size+2) for _ in range(size)]
    for x, row in enumerate(a, 1):
        if x in (n-2, n-3):
            s = 3
        elif x <= n and x % 2:
            s = 2
        elif x < n-3 and x % 4 == 0:
            s = gain if x == n-7 else 1
        else:
            s = 0
        row[x-1] = row[-2] = Q(7 if s else 1)
        if x > 4:
            row[x-5] = Q(-1)
        if s:
            row[x+s-1], row[-1] = Q(-6), Q(6)
    for i, row in enumerate(a):
        for j in range(i+1, size):
            if a[j][i]:
                scale = a[j][i]/row[i]
                for k in range(i, size+2):
                    if row[k]:
                        a[j][k] -= scale*row[k]
    answer = [(0, 0)]*(size+1)
    for i in reversed(range(size)):
        row = a[i]
        answer[i+1] = tuple((row[size+c]-sum(row[k]*answer[k+1][c]
                                             for k in range(i+1, size) if row[k])) / row[i]
                            for c in (0, 1))
    return answer


def decimal(x):
    with localcontext() as ctx:
        ctx.prec = 32
        return format(Decimal(x.numerator)/Decimal(x.denominator), '.16E')


def means():
    rows = []
    for m in SIZES:
        for gain in (1, 2):
            check_groups(m, gain)
            values = excursion(m, gain)
            residual(m, gain, values)
            if m <= 32:
                assert values == matrix(m, gain)
            t, f = values[4*m+3]
            assert gain == 1 or f < Q(421, 14)
            rows.append((m, 4*m+3, gain, m+1, m if gain == 1 else 1,
                         decimal(f), decimal(t), decimal(f/4**m),
                         str(f) if m <= 6 else '', str(t) if m <= 6 else ''))
    return 'm,N,gain,K_equals_B,L_equals_J,F,T,F_over_4powm,F_exact_small,T_exact_small\n' + table(rows)


if __name__ == '__main__':
    print(interventions(), end='')
    print(means(), end='')
