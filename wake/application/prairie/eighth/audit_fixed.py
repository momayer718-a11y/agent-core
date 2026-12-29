"""Audit the fixed installation independently of the survey generators."""
from collections import Counter
from itertools import permutations
from math import factorial, comb
from audit import (check, compare, records, graph, observed_joins, grouped,
                   signals, positions, forward)
from audit_wall import static, full


def eight(source):
    ps = list(permutations(range(1, 9)))
    adj = graph(ps)
    col = '01010101'
    states = [positions(p, col, 8) for p in ps]
    free = signals(states, 16, adj)
    bad = observed_joins(ps, adj, col)
    end, jam = forward(adj, [int(p[3] % 2 == 0) for p in ps], 4, 1)
    hist = {label: Counter() for label in 'ABC'}
    total = 0
    for i, p in enumerate(ps):
        if p[3] % 2:
            continue
        total += 1
        if jam >> i & 1:
            continue
        d = 2*len(set(p[:3]) - {1, 2, 3})
        check({x for x, starts in end.items() if starts >> i & 1} == {d}, p)
        if not d:
            continue
        check(d <= 4, p)
        hist['A'][str(d)] += 1
        if free[i] != {d}:
            check(d == 2, p)
            hist['B'][str(d)] += 1
            if d not in grouped(p, col, bad[i]):
                hist['C'][str(d)] += 1
    compare(source, dict(m=1, mode='all', total=total, errors=0, first=None, **hist))
    print('fixed small', total, hist)


def inputs(m, k, narrow):
    # Enumerate unconstrained low and high permutations independently and filter.
    t, n = 2*m+1, 4*m+4
    j = t+1
    upper = []
    for high in permutations(range(j+1, n+1)):
        if any(x % 2 for x in high[:k]):
            continue
        if narrow and (high[0] != n or high[-3:] != (j+3, j+2, j+1)):
            continue
        upper.append(high)
    for low in permutations(range(1, t+1)):
        if any(x % 2 == 0 for x in low[-k:]):
            continue
        if narrow and (low[:2] != (t, t-1) or low[-1] != 1):
            continue
        for high in upper:
            yield low[:-k] + high[:k] + (j,) + high[k:] + low[-k:]


def dependencies(p):
    prior = [0]*(len(p)+1)
    later = [0]*(len(p)+1)
    for i, y in enumerate(p):
        for x in p[:i]:
            if x < y:
                prior[y] |= 1 << x
                later[x] |= 1 << y
    return prior, later


def span(x, y, z, prior, later):
    start = (prior[x] | prior[y] | prior[z]).bit_count()
    stop = len(prior)-3-(later[x] | later[y] | later[z]).bit_count()
    return range(start, stop)


def triplets(p):
    pre, post = dependencies(p)
    links = set()
    for i, y in enumerate(p):
        for x in p[:i]:
            if x < y or x % 2 == y % 2:
                continue
            for z in p[i+1:]:
                if y > z and z % 2 == x % 2:
                    links.update(span(x, y, z, pre, post))
    return links


def blocks(source, m, k, narrow):
    t, n = 2*m+1, 4*m+4
    c = (0, 1)*(n//2)
    row = dict(m=m, k=k, mode='limited' if narrow else 'wide', total=0, through=0,
               errors=0, first=None, A=0, B=0, C=0)
    for p in inputs(m, k, narrow):
        row['total'] += 1
        row['through'] += full(p)
        check(static(p, c, t+1, 1) == (0, 2*k), p)
        row['A'] += 1
        links = triplets(p)
        if links.intersection({t-2, t}):
            row['B'] += 1
            if 2*k not in grouped(p, c, links):
                row['C'] += 1
    if narrow:
        count = (comb(m-1, k-1)*factorial(k-1)*factorial(t-k-2))**2
        check(row['C'] == row['through'] == count, row)
    else:
        count = comb(m+1, k)**2 * factorial(k)**2 * factorial(t-k)*factorial(n-t-1-k)
    check(row['total'] == count, row)
    compare(source, row)
    return count


def long_case(m, k, reverse):
    t, n = 2*m+1, 4*m+4
    j = t+1
    c = (0, 1)*(n//2)
    a, u, r, v = [], [], [], []
    for x in range(1, n+1):
        if x in {t, t-1, n, j, j+1, j+2, j+3, 1}:
            continue
        if x <= t:
            (v if x % 2 and x < 2*k else a).append(x)
        else:
            (u if x % 2 == 0 and x > n-2*k else r).append(x)
    if reverse:
        for block in a, u, r, v:
            block.reverse()
    p = (t, t-1, *a, n, *u, j, *r, j+3, j+2, j+1, *v, 1)
    check(full(p) and static(p, c, j, 1) == (0, 2*k), p)
    pre, post = dependencies(p)
    left = span(t, t-1, 1, pre, post)
    right = span(n, j+3, j+2, pre, post)
    check(left == range(t-2) and right == range(t-k+1, n-2), p)
    joined = set(left).union(right)
    check(t in joined and 2*k not in grouped(p, c, joined), p)


def audit_fixed():
    source = records('fixed')
    eight(source)
    wide = sum(blocks(source, 2, k, False) for k in range(1, 4))
    limited = sum(blocks(source, m, k, True) for m in (2, 3) for k in range(1, m+1))
    long = 0
    for m in range(4, 33):
        for k in range(1, m+1):
            for reverse in (True, False):
                long_case(m, k, reverse)
                long += 1
            compare(source, dict(m=m, k=k, mode='bounds', total=2, through=2,
                                 errors=0, first=None))
    check(next(source, None) is None, 'extra fixed records')
    print('wide, limited, large', wide, limited, long)


if __name__ == '__main__':
    audit_fixed()
