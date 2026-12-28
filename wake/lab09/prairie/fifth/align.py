"""Reassemble minimal preimages with the same exact future."""
from census import subs, ones, budget, START, process_time
from collections import Counter
import json


def pool():
    with open('wide.json') as f:
        d = json.load(f)
    rows = dict(d['rows'])
    stock = set()
    for n, k in rows.items():
        name, end = d['targets'][k-1]
        if n.bit_count() > 7 or name != 'blinker':
            continue
        if any(rows.get(t) == k for t in subs(n) if t != n):
            continue
        u, v = end[1]
        pts = [divmod(z.bit_length()-1, 5) for z in ones(n)]
        p = [(r-u, c-v) for r, c in pts]
        if end[0][0] != u:
            p = [(c, r) for r, c in p]
        stock.add(tuple(sorted(p)))
    return sorted(stock, key=lambda s: (len(s), s))


def pairs(stock):
    groups = list(map(frozenset, stock))
    bounds = [(min(r), max(r), min(c), max(c)) for r, c in map(lambda x: zip(*x), stock)]
    for j, q in enumerate(groups):
        a, b, c, d = bounds[j]
        for i in range(j):
            p = groups[i]
            if len(p)+len(q) > 13:
                break
            if not p.isdisjoint(q):
                continue
            e, f, g, h = bounds[i]
            height = max(b, f)-min(a, e)+1
            width = max(d, h)-min(c, g)+1
            if min(height, width) > 4 or max(height, width) > 5:
                yield i, j


W = 80
O = 40*W+40


def pack(p):
    return sum(1 << (O+r*W+c) for r, c in p)


def tick(x):
    a, b = x >> W, x << W
    low = mid = high = 0
    for v in (a, b, a >> 1, a << 1, b >> 1, b << 1, x >> 1, x << 1):
        high ^= mid & low & v
        mid ^= low & v
        low ^= v
    return mid & ~high & (x | low)


H = pack([(0, -1), (0, 0), (0, 1)])
V = tick(H)


def kind(x):
    if not x:
        return '0'
    if x == H:
        return 'H'
    if x == V:
        return 'V'
    if x.bit_count() == 3 and x // (x & -x) in (7, 1+(1 << W)+(1 << (2*W))):
        return 'D'
    return 'X'


def evolve(x):
    previous = None
    for t in range(2, 33, 2):
        x = tick(tick(x))
        if t == 12:
            early = kind(x)
        if x == previous or not x:
            break
        previous = x
    late = kind(x)
    return (early if t >= 12 else late) + late


def first(a, b):
    x = a | b
    for t in range(33):
        if x == a == b:
            return t
        x, a, b = tick(x), tick(a), tick(b)
    raise AssertionError


def study():
    stock = pool()
    print(len(stock), Counter(map(len, stock)), flush=True)
    assert max(abs(v) for p in stock for cell in p for v in cell) <= 7
    seeds = list(map(pack, stock))
    assert all(evolve(x) == 'HH' for x in seeds)
    late = [tick(x) != V for x in seeds]
    cache, codes, hits = {}, [], []
    for i, j in pairs(stock):
        s = seeds[i] | seeds[j]
        if s not in cache:
            if len(cache) >= 1151424:
                raise OverflowError
            if len(cache) % 512 == 0:
                budget()
            cache[s] = evolve(s)
        code = cache[s]
        codes.append(code)
        if 'H' in code:
            hits.append([i, j, first(seeds[i], seeds[j])])
    return dict(pool=stock, slow=late, codes=''.join(codes), hits=hits)


def report(d):
    for slow in (False, True):
        counts, unique = Counter(), {}
        for z, (i, j) in enumerate(pairs(d['pool'])):
            if slow and not (d['slow'][i] and d['slow'][j]):
                continue
            tag = d['codes'][2*z:2*z+2]
            counts[tag] += 1
            unique[pack(d['pool'][i]) | pack(d['pool'][j])] = tag
        print('slow' if slow else 'all', sum(counts.values()), counts, len(unique), Counter(unique.values()))
    print('first', Counter(r[2] for r in d['hits']), d['hits'][:10])
    print('CPU seconds', process_time()-START)


if __name__ == '__main__':
    d = study()
    with open('aligned.json', 'x') as f:
        json.dump(d, f, separators=(',', ':'))
        print(file=f)
    report(d)
