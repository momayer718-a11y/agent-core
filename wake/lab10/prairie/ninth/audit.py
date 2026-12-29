"""Independent absolute coordinates and a contact calendar for the founders."""
from collections import Counter
from functools import lru_cache
from itertools import combinations
from math import comb
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def check(ok, info):
    if not ok:
        raise AssertionError(info)


def read(name):
    with (ROOT/(name+'.csv')).open(encoding='ascii') as f:
        next(f)
        for line in f:
            yield tuple(map(int, line.split(',')))


def same(name, rows):
    other = read(name)
    for i, row in enumerate(rows):
        check(next(other, None) == tuple(row), (name, i, row))
    check(next(other, None) is None, name)


def physical(n, d, deadline, balls, disabled=(), fast_last=False):
    car = 0
    pos = [x for x, wait in balls]
    until = [wait for x, wait in balls]
    path, seen = [], {}
    for t in range(100001):
        if t == deadline:
            return path, []
        key = (deadline-t, tuple(((x-car) % n, max(0, b-t))
                                 for x, b in zip(pos, until)))
        if key in seen:
            return path, path[seen[key]:]
        check(t < 100000, ('censored', n, d, balls))
        seen[key] = len(path)
        path.append(key)
        car += 2 if t+1 == deadline and not fast_last else 3
        for j in range(len(pos)):
            if t >= until[j]:
                pos[j] += 1
            if pos[j] % n == car % n:
                deadline = t+d+2
                if j not in disabled:
                    until[j] = t+d+1
    raise AssertionError('unreachable')


def founders(n, d, k):
    # Solve the first return at constant speed. Merge all eventual event
    # times from their first occurrences, then reconstruct by event ages.
    p = next((t for t in range(1, k*d+1) if (2*t+min(d, t)) % n == 0), 0)
    old, count = set(), 0
    if p <= d:
        return count, old
    for first in combinations(range(1, n//2), k):
        clock = sorted({0} | {t for x in first for t in range(x, first[-1]+p+1, p)})
        if max(y-x for x, y in zip(clock, clock[1:])) > d:
            continue
        count += 1
        for t in range(p):
            ages = [(t-x) % p for x in first]
            group = tuple(sorted(((-2*i-min(d, i)) % n, max(0, d-i)) for i in ages))
            old.add((d+1-min(ages), group))
    return count, old


def identities(cycle):
    return {j for _, lanes in cycle for j, (x, b) in enumerate(lanes) if not x}


def letters(cycle):
    return tuple(tuple(j for j, (x, b) in enumerate(lanes) if not x)
                 for a, lanes in cycle)


def moving(c, j):
    return 0 < sum(b[j][1] == 0 for a, b in c) < len(c)


def classification(base, actual):
    h, c = actual
    if not c:
        return 0, -1
    if base[0] in c:
        return 1, (c.index(base[0])*(-1)-len(h)) % len(c)
    if identities(base) != identities(c):
        return 4, -1
    a, b = letters(base), letters(c)
    # Compare the two periodic sequences over a common multiple.
    from math import lcm
    size = lcm(len(a), len(b))
    aa = a*(size//len(a))
    bb = b*(size//len(b)+1)
    if any(aa == bb[k:k+size] for k in range(len(b))):
        return 2, -1
    return 3, -1


@lru_cache(50000)
def life(n, d, a, lanes, disabled=()):
    h, c = physical(n, d, a, lanes, disabled)
    return -1 if c else len(h)


def durations(n, d, s, k):
    a, b = s
    if k == 2:
        return (life(n, d, a, b[1:]), life(n, d, a, b, (0,)))
    return (life(n, d, a, b[1:]), life(n, d, a, (b[0],)+b[2:]),
            life(n, d, a, b[2:]), life(n, d, a, b, (0, 1)))


def branch(key, weight, k):
    n, d, a, *raw = key
    lanes = tuple(zip(raw[::2], raw[1::2]))
    stop = lanes[:-2]+((0, d), lanes[-1])
    prefix, base = physical(n, d, d+1, stop)
    check(len(base) == len(prefix) > 0, key)
    h, c = physical(n, d, a, lanes)
    kind, offset = classification(base, (h, c))
    keep = physical(n, d, a, stop)
    push = physical(n, d, d+1, lanes)
    bkind, pkind = classification(base, keep)[0], classification(base, push)[0]
    days, start = (-1 if c else len(h)), len(h)-len(c)
    entry = durations(n, d, (a, lanes), k)
    phases = [durations(n, d, s, k) for s in c]
    if k == 2:
        hit = [i for i, (_, b) in enumerate(h) if not b[0][0]]
        uses = sum(i >= start for i in hit)
        once = days
        if hit:
            cut = durations(n, d, h[hit[0]], k)[0]
            once = hit[0]+cut if cut > 0 else -1
        live = sum(z[0] < 0 for z in phases)
        return (*key, weight, len(base), days, len(c), start, kind, offset,
                len(hit), uses, *entry, once, live, int(uses > 0 and entry[0] > 0
                and not live), -1 if keep[1] else len(keep[0]), bkind,
                -1 if push[1] else len(push[0]), pkind)
    casts = identities(c)
    roll = moving(c, 0) and moving(c, 1)
    live = [sum(q[j] < 0 for q in phases) for j in range(4)]
    post = sum(life(n, d, expiry, b[:2]) < 0 for expiry, b in c)
    strict = casts == {0, 1} and roll and min(entry[:3]) > 0 and not any(live[:3])
    return (*key, weight, len(base), days, start, len(c), kind, offset,
            sum(v == 1 for v, _ in h), sum(v == 1 for v, _ in c),
            sum(2**i for i in casts), int(roll), *entry, *live, post,
            int(strict), bkind, pkind)


def category(n, d, a, balls, c):
    if not c:
        return 0
    if min(t for t, _ in c) == 1:
        return 1
    if identities(c) != {2, 3}:
        return 2
    seq = [q for q in letters(c) if q]
    if any(len(z) != 1 or z == seq[i-1] for i, z in enumerate(seq)):
        return 3
    if not all(moving(c, j) for j in (2, 3)):
        return 4
    return 5 if life(n, d, a, balls[:2]) < 0 else 6


def rebuild(k):
    pool, selected, total = [], [], Counter()
    for n in range(6, 41 if k == 2 else 29, 2):
        for d in range(1, min(9, n//2)):
            valid, old = founders(n, d, k)
            classes = Counter()
            ticks = events = 0
            for a, group in old:
                for gone in set(group):
                    rest = list(group)
                    rest.remove(gone)
                    for x, y in combinations(range(1, n, 2), 2):
                        balls = (*rest, (x, 0), (y, 0))
                        h, c = physical(n, d, a, balls)
                        gate = category(n, d, a, balls, c) if k == 3 else int(bool(c))
                        classes[gate] += 1
                        if gate != (6 if k == 3 else 1):
                            continue
                        nt = 0
                        for i, (expiry, b) in enumerate(c):
                            if expiry != d+1:
                                continue
                            check(c[i-1][0] > 1, (n, d, c))
                            idle = sorted(b[:-2])
                            check(all(x and not z for x, z in idle), b)
                            other, = [z for z in b[-2:] if z[0]]
                            # Use the observed post-motion gaps. The contacting
                            # bead had finished its old brake before arriving.
                            key = (n, d, c[i-1][0]-1,
                                   *(v for bead in idle for v in bead), 0, 0, *other)
                            total[key] += 1
                            nt += 1
                        ticks += len(c)
                        events += nt
                        selected.append((n, d, a, *gone, *(v for z in rest for v in z),
                                         x, y, len(h)-len(c), len(c), nt))
            summary = [classes[1]] if k == 2 else [classes[i] for i in range(7)]
            pool.append((n, d, comb(n-1, k+2), valid*comb(n//2, 2),
                         sum(classes.values()), *summary, ticks, events))
    names = ('pool', 'source', 'miss') if k == 2 else ('install', 'chosen', 'reroute')
    same(names[0], pool)
    same(names[1], sorted(selected))
    data = [branch(key, weight, k) for key, weight in sorted(total.items())]
    same(names[2], data)
    return len(selected), sum(total.values()), len(total)


if __name__ == '__main__':
    for k in [2, 3]:
        print(k, rebuild(k), flush=True)
