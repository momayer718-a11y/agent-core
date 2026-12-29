"""Audit the geometry census with one time bitset per site."""
from collections import Counter, defaultdict
from itertools import combinations

from check_first import ab, cells, mask, records, rollers


def physical(m, x, skipped=False):
    c = cells(x,m)
    seen = {}
    path = []
    for t in range(100_001):
        if t >= 8:
            key = t % 13, c
            if key in seen:
                return path, seen[key]
            seen[key] = t
        path.append(c)
        swept = t % 13 in ((3,9) if skipped else (3,10))
        c, _, _ = rollers(c,m,swept)
    raise AssertionError('initial path')


def time_masks(m, path):
    full = (1 << len(path)) - 1
    occupied = [0]*m
    for i,c in enumerate(path):
        for j in c:
            occupied[j] |= 1 << i
    return [full ^ value for value in occupied]


def loss(bits):
    return (bits & -bits).bit_length()-1


def shapes(pads):
    if pads == (2,3,4):
        return 'base'
    return 'continuous' if pads[-1] - pads[0] == 2 else 'split'


def describe(m, p, trace):
    each = set()
    stalled = False
    for c in trace:
        on = set(c).intersection(p)
        assert on
        if len(on) == 1:
            each.update(on)
        if any((j+1)%m in c for j in on):
            stalled = True
    return int(stalled), int(each == set(p))


def release(m, a, b, c, p, action):
    seen = set()
    for t in range(100_001):
        if not set(p).intersection(c):
            return t
        key = a,b,c,t>0
        if key in seen:
            return -1
        seen.add(key)
        c, _, _ = rollers(c,m,b == 3 and action != 'cut')
        a,b,_,_,_ = ab(a,b,action != 'ban' and (t>0 or action!='skip'))
    raise AssertionError('intervention')


def audit_third():
    pool = defaultdict(list)
    hist = Counter()
    entries, negative = {}, {}
    wheels = {}
    for m in range(6,19):
        tests = [(p, shapes(p), mask(p)) for p in combinations(range(2,m),3)]
        for x in range(1,1 << m):
            if x & (x << 1) or (x & 1 and x >> (m-1)):
                continue
            k = x.bit_count()
            initial = cells(x,m)
            pool[m,k].append(initial)
            if m-3 in initial or (-10)%m not in initial:
                continue
            path, pre = physical(m,x)
            u = time_masks(m,path)
            # In this layer S is free all the way through the first check.
            s = time_masks(m,[tuple((j+t)%m for j in initial) for t in range(16)])
            use = min((mask(path[t]), t) for t in range(pre,len(path)) if t%13 == 6)
            seed, t = use
            wheel = path[t:] + path[pre:t]
            for (i,j,h),group,z in tests:
                du = loss(u[i] & u[j] & u[h] & -128)
                ds = loss(s[i] & s[j] & s[h] & -128)
                hist[m,group,du,ds] += 1
                if du < 0 and 11 <= ds <= 15:
                    p = (i,j,h)
                    assert wheels.setdefault((m,z,seed),wheel) == wheel
                    zero = int(not (u[i] & u[j] & u[h]))
                    entries[m,x,z] = (seed,ds,zero,*describe(m,p,path[7:]))
                if 11 <= du <= 15 and ds < 0:
                    negative[m,x,z] = du
    listed = {(int(r['m']),r['shape'],int(r['dU']),int(r['dS_to15'])):int(r['n'])
              for r in records('holes.csv')}
    assert listed == hist and sum(hist.values()) == 1_279_818
    fixture = set()
    for r in records('phase_tests.csv'):
        m,z,seed = (int(r[f]) for f in ('m','pads','seed'))
        k,p = seed.bit_count(),cells(z,m)
        fixture.add((m,k,z))
        wheel = wheels.pop((m,z,seed))
        assert len(wheel) == int(r['period'])
        assert describe(m,p,wheel) == (int(r['stalled']),int(r['single_each']))
        free = sum(len({(i-v)%m for i in p for v in init}) == m for init in pool[m,k])
        assert free == int(r['free'])
        a, b = cells(5909,14),0
        tests = defaultdict(list)
        for j,c in enumerate(wheel):
            na,nb,use,_,_ = ab(a,b,True)
            assert rollers(c,m,b == 3)[0] == wheel[(j+1)%len(wheel)]
            tests['cut'].append(release(m,a,b,c,p,'cut'))
            if use:
                tests['uses'].append(j)
                for trial in ('ban','skip'):
                    tests[trial].append(release(m,a,b,c,p,trial))
            a,b = na,nb
        for name, series in tests.items():
            assert list(map(int,r[name].split())) == series
        assert int(r['needs']) == int(-1 not in tests['cut'])
        assert int(r['mutual']) == int(-1 not in tests['cut']+tests['ban'])
    assert not wheels
    reverse = {}
    for (m,x,z),du in negative.items():
        if (m,x.bit_count(),z) not in fixture:
            continue
        p = set(cells(z,m))
        path, _ = physical(m,x,True)
        ds = next((j for j,c in enumerate(path) if j>=7 and not p.intersection(c)),-1)
        reverse[m,x,z] = du,ds
    assert reverse == {(int(r['m']),int(r['mask']),int(r['pads'])):(int(r['dU']),int(r['dS']))
                       for r in records('reverse.csv')}
    assert entries == {(int(r['m']),int(r['mask']),int(r['pads'])):
                       tuple(int(r[n]) for n in ('seed','dS','zero','stalled','single_each'))
                       for r in records('admitted.csv')}
    assert len(entries) == 225 and len(reverse) == 71
    print('site-time coverage and real cuts OK', sum(hist.values()), len(entries),len(reverse))
    rollers.cache_clear()


if __name__ == '__main__':
    audit_third()
