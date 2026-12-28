"""Zero intermediate writes in the pooled ring. All rotations are physical reruns."""
from collections import Counter
from itertools import product

import independent
import ring


def colours(n):
    if n == 5:
        return [{i, (i+1) % 5} for i in range(5)]
    if n % 3 == 0:
        word = ('123'*(n//3))[:-1]+'4'
    elif n == 8:
        word = '12341243'
    else:
        k = n % 3
        word = '123'*((n-4*k)//3)+'1234'*k
    return [{0, int(c)} for c in word]


def align(s, i, j):
    # Apply the same column exchange to every group.
    def exchange(v):
        return v ^ ((1 << j) | 1) if (v ^ (v >> j)) & 1 else v
    return [exchange(v) for v in s[i:]+s[:i]]


def check(n, q):
    sets = colours(n)
    assert len(sets) == n and all(len(u) == 2 for u in sets)
    assert all(len(u & sets[i-1]) == 1 and u & sets[i-2] <= sets[i-1]
               for i, u in enumerate(sets))
    assert all(sets != sets[k:]+sets[:k] for k in range(1, n))
    start = [sum(((1 << q)-1) << (q*c) for c in u) for u in sets]
    a, b = independent.compare(n, q, (start, True, {}))
    for t in range(2, 3*n+1):
        assert a[t] == a[t-2][-1:]+a[t-2][:-1]
    observations = []
    for t in range(2*n, 3*n+1):
        if a[t] == b[t]:
            observations.append([t, None])
            continue
        i = next(k for k in range(n) if a[t][k] != b[t][k])
        j = (a[t][i] ^ b[t][i]).bit_length()-1
        rotated = align(start, i, j)
        x = [ring.path(rotated, q, c, True, {})[t][0] & 1 for c in range(2)]
        observations.append([t, [i, j], x])
    return dict(n=n, q=q, start=start, observations=observations)


def collect():
    totals = Counter()
    rows = []
    for n, q in product(range(5, 33), range(2, 7)):
        row = check(n, q)
        rows.append(row)
        totals['runs'] += 4
        for obs in row['observations']:
            t, ij = obs[:2]
            totals['whole' if t % n == 0 else 'partial'] += 1
            totals['wrong_phase'] += (t % n == 0) != (ij is None)
            if ij is not None:
                totals['runs'] += 2
                totals['failed_x'] += obs[2][0] == obs[2][1]
    return dict(summary=dict(totals), rows=rows)
