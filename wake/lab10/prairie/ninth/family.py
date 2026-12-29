"""Once the first pair has left the job, let a successor miss one contact."""
from collections import Counter
from math import gcd

from ring import bits, coast, drop, fire, participants, run, write

SOURCE = 'm,e,h,t,s,r'
BRANCH = SOURCE+',life,period,slow,slow_loop,cast,first,direct,same_timing,same_shape,same_labels'
CUT = SOURCE+',no_A,no_E,neither,free,fast,normal_period'
PLACE = SOURCE+',E_gap,h_equiv,original,legal,life,cast,direct'
RETURN = SOURCE+',A_time,q,delete_life,delete_XY,miss_life,miss_XY,same_labels'


def params():
    for e in range(3, 13):
        for m in range(2*e+1, 5*e//2+1):
            if m % 3 == 0:
                continue
            low = 2*m-3*e
            for h in range(1, low):
                for t in range(low, 2*e+1):
                    yield m, e, h, t


def history(m, e, h, t):
    # Back up h+1 ticks to the empty-brake initial state.
    n, d, p = 2*m, 2*e, 2*m-e
    j = p-d-h
    start = (2*(h+1), 2, 2*(h+1+j), (2*d+1+2*(h+1)) % n,
             (2*d+1+2*(t+h+1)) % n)
    assert len(set(start)) == 5 and min(start) > 0
    before = run(n, d, (d+1, tuple((z, 0) for z in start)))
    s = before.path[h+1]
    assert s in before.cycle and s[1][0] == (0, d)
    assert all(a > 1 for a, _ in before.path) and participants(before.cycle) == 7
    assert s[1][1] == ((-3*h) % n, d-h)
    after = run(n, d, drop(s, 4))
    assert participants(after.cycle) == 12
    assert bits(after.path[d+1]) == 4 and bits(after.path[d+1+t]) == 8
    assert after.period == p*m//gcd(m, p)
    assert sum(a == 1 for a, _ in after.path) == 1
    return after


def contact(cycle, start, when):
    return cycle[(when-start) % len(cycle)]


def event(n, d, route, when):
    c = route.cycle
    pre = coast(n, contact(c, route.start, when-1))
    assert fire(d, pre) == contact(c, route.start, when)
    return pre


def same_timing(w, z):
    if not z:
        return 0
    from math import lcm
    a = bytes(bits(s).bit_count() for s in w)
    b = bytes(bits(s).bit_count() for s in z)
    size = lcm(len(a), len(b))
    return int(a*(size//len(a)) in b*(size//len(b)+1))


def is_direct(u):
    return int(bool(u.period) and participants(u.cycle) == 3
               and sum(a == 1 for a, _ in u.path) == 1
               and all(a > 1 for a, _ in u.cycle))


def controls(key, pre, u, normal, cuts, places, returns):
    m, e, h, t, s, r = key
    n, d = 2*m, 2*e
    a, lanes = pre
    removed = [run(n, d, drop(pre, mask)).life for mask in (1, 2, 3)]
    free = run(n, d, pre, free=3)
    last = u.path[a-1]
    assert last[0] == 1
    _, updated = coast(n, (2, last[1]))
    fast = run(n, d, fire(d, (0, updated)))
    cuts.append((*key, *removed, free.life, -1 if fast.period else a+fast.life,
                 normal.period))
    A, E = lanes[0][0], lanes[1][0]
    for z in range(1, n, 2):
        if z == A:
            continue
        state = (a, (lanes[0], (z, 0), *lanes[2:]))
        v = run(n, d, state)
        alt = ((A-z) % n)//2
        places.append((*key, z, alt, int(z == E), int(alt < 2*m-3*e),
                       v.life, participants(v.cycle), is_direct(v)))
    for i, phase in enumerate(u.cycle):
        if bits(phase) != 1:
            continue
        gone = run(n, d, drop(phase, 3))
        q = next(lag for lag in range(1, d+1) if
                 bits(u.cycle[(i+lag) % u.period]))
        fault = event(n, d, u, u.start+i+q)
        assert bits(fault) == 2
        second = run(n, d, fault)
        returns.append((*key, u.start+i, q, gone.life,
                        int(participants(gone.cycle) == 3), second.life,
                        int(participants(second.cycle) == 12),
                        int(bool(second.cycle) and second.cycle[0] in normal.cycle)))


def sweep():
    branches, cuts, places, returns = [], [], [], []
    for m, e, h, t in params():
        n, d, p = 2*m, 2*e, 2*m-e
        base = history(m, e, h, t)
        c = base.cycle
        labelled = set(c)
        shapes = {(a, tuple(sorted(b))) for a, b in c}
        for k in range(m//gcd(m, p)):
            for s, r in ((k*p, t), (k*p+t, p-t)):
                key = m, e, h, t, s, r
                pre = event(n, d, base, d+1+s+r)
                assert bits(pre) in (4, 8)
                u = run(n, d, pre)
                v = u.cycle
                direct = is_direct(u)
                first = bits(u.path[pre[0]]) if len(u.path) > pre[0] else 0
                branches.append((*key, u.life, u.period,
                                 sum(a == 1 for a, _ in u.path),
                                 sum(a == 1 for a, _ in v),
                                 participants(v), first, direct, same_timing(c, v),
                                 int(bool(v) and (v[0][0], tuple(sorted(v[0][1]))) in shapes),
                                 int(bool(v) and v[0] in labelled)))
                if direct:
                    controls(key, pre, u, base, cuts, places, returns)
                if max(map(len, (branches, cuts, places, returns))) > 5000000:
                    raise RuntimeError(('denominator limit', key))
    return [('branches', BRANCH, branches), ('cuts', CUT, cuts),
            ('places', PLACE, places), ('return', RETURN, returns)]


if __name__ == '__main__':
    tables = sweep()
    write(tables)
    data, cuts, places, returns = [z[2] for z in tables]
    print('branches', Counter((z[10], z[12], z[13], z[14], z[15]) for z in data))
    print('forecast errors', sum(z[12] != ((z[4]+5*z[1]+1) % z[0] == 0 and
          2*z[0]-3*z[1] <= z[0]-z[2] <= 2*z[1]) for z in data))
    print('ablation', Counter(tuple(i < 0 for i in z[6:11]) for z in cuts))
    print('moves', Counter((z[8], z[9], z[11], z[12]) for z in places))
    print('returns', Counter((z[9], z[11], z[12]) for z in returns))
    print('both', len({z[:6] for z in returns if z[9] and z[11]}))
