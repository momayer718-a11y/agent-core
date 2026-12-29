"""One parity sensor and one fixed starting phase. Public ranks start at 1."""
from collections import Counter
from itertools import combinations, permutations, product
import json
from masks import strings, targets, edge_tally, enumerator
from rod import machine, through
from wall import classify


def config(m):
    n = 4*m+4
    t = 2*m+1
    return n, t, t+1, (0, 1)*(n//2)


def batches(m, k, mode):
    n, t, j, _ = config(m)
    small = set(range(1, t+1))
    large = set(range(j+1, n+1))
    if mode == 'wide':
        us = combinations(range(j+2, n+1, 2), k)
        vs = list(combinations(range(1, t+1, 2), k))
    elif mode == 'limited':
        us = [u+(n,) for u in combinations(range(j+4, n, 2), k-1)]
        vs = [(1,)+v for v in combinations(range(3, t, 2), k-1)]
    else:
        us = [tuple(range(n-2*k+2, n+1, 2))]
        vs = [tuple(range(1, 2*k, 2))]
    for u, v in product(us, vs):
        a = sorted(small.difference(v))
        r = sorted(large.difference(u))
        if mode == 'wide':
            for x, y, z, w in product(*map(permutations, [a, u, r, v])):
                yield x + y + (j,) + z + w
        else:
            blocks = (a[:-2], u[:-1], r[3:], v[1:])
            if mode == 'limited':
                orders = product(*map(permutations, blocks))
            else:
                orders = [tuple(tuple(x[::step]) for x in blocks) for step in [1, -1]]
            for x, y, z, w in orders:
                yield (t, t-1) + x + (n,) + y + (j,) + z + (j+3, j+2, j+1) + w + (1,)


def tiny():
    n, t, j, c = config(1)
    ps = [p for p in permutations(range(n)) if c[p[t]] == 1]
    reachable = [1]*len(ps)
    plain = None
    for mask in strings(n):
        f = enumerator(c, [x ^ y for x, y in zip(mask, mask[1:])])
        v = list(map(f, ps))
        if mask.count(1) == mask[t] == 1:
            plain = v
        for i, x in enumerate(v):
            if x.bit_count() == 1:
                reachable[i] |= x
        f.cache_clear()
    f = machine(c, t, t, 1)
    hist = {name: Counter() for name in 'ABC'}
    row = dict(m=1, mode='all', total=len(ps), errors=0, first=None)
    for i, p in enumerate(ps):
        g, h = f(p, 1)
        if h or g.bit_count() != 1 or g < 4:
            continue
        d = g.bit_length()-1
        hist['A'][str(d)] += 1
        if plain[i] & ~g:
            hist['B'][str(d)] += 1
            if not (reachable[i] & g):
                hist['C'][str(d)] += 1
        if d != 2*sum(x >= t for x in p[:t]) or d > 4 or (plain[i] & ~g and d > 2):
            row['errors'] += 1
            if row['first'] is None:
                row['first'] = [x+1 for x in p]
    row.update(hist)
    f.cache_clear()
    return row


def check_triplets(q, m, k, c):
    """Check the two claimed runs of compulsory edge joins, no all-mask scan."""
    n, t, j, _ = config(m)
    groups = []
    for triple in [(t, t-1, 1), (n, j+3, j+2)]:
        pairs = [(q.index(x), x) for x in triple]
        if pairs != sorted(pairs) or not (triple[0] % 2 == triple[2] % 2 != triple[1] % 2):
            return False
        before = sum(any(i < a and x < y for a, y in pairs) for i, x in enumerate(q))
        after = sum(any(i > a and x > y for a, y in pairs) for i, x in enumerate(q))
        groups.append((before+1, n-after-2))
    if groups != [(1, t-2), (t-k+2, n-2)]:
        return False
    w = edge_tally(tuple(x-1 for x in q), c)
    if k == 1:
        return w[t-1] == 1 and min(sum(w[:t-1]), sum(w[t:])) > 2
    if k == 2:
        return min(sum(w[:t-1]), sum(w[t-1:])) > 4
    return sum(w) > 2*k


def survey(m, k, mode):
    n, t, j, c = config(m)
    row = dict(m=m, k=k, mode=mode, total=0, through=0, errors=0, first=None)
    if mode != 'bounds':
        row.update(A=0, B=0, C=0)
    for q in batches(m, k, mode):
        p = tuple(x-1 for x in q)
        row['total'] += 1
        valid = (sorted(q) == list(range(1, n+1)) and q[t] == j and
                 sum(x > t for x in q[:t]) == k and classify(p, c, t, 1) == (0, 2*k))
        spans = through(p)
        row['through'] += spans
        if mode != 'bounds':
            weights, possible, joined = targets(p, c)
            # Centre mask bends at triples beginning at j-2 or j (one based).
            different = bool(joined & ((1 << (j-3)) | (1 << (j-1))))
            escape = not (possible >> (2*k) & 1)
            row['A'] += valid
            row['B'] += valid and different
            row['C'] += valid and different and escape
            if mode == 'limited':
                valid &= different and escape and spans
        else:
            valid &= spans and check_triplets(q, m, k, c)
        if not valid:
            row['errors'] += 1
            if row['first'] is None:
                row['first'] = q
    return row


def rows():
    yield tiny()
    for k in range(1, 4):
        yield survey(2, k, 'wide')
    for m in (2, 3):
        for k in range(1, m+1):
            yield survey(m, k, 'limited')
    for m in range(4, 33):
        for k in range(1, m+1):
            yield survey(m, k, 'bounds')


if __name__ == '__main__':
    for row in rows():
        print(json.dumps(row, separators=(',', ':')))
