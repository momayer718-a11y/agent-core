"""Separate enumeration, grounded matrix comparisons and closed-form grouping."""
from collections import Counter, defaultdict
import csv
from fractions import Fraction as F
from itertools import combinations, product
from math import comb, gcd, lcm, prod


def canonical(s):
    # Read into a stack, sorting sibling strings directly rather than by size.
    stack = []
    for sym in s:
        if sym == '(':
            stack.append([])
        else:
            code = '('+''.join(sorted(stack.pop()))+')'
            if stack:
                stack[-1].append(code)
    return code


def adjacency(word):
    edges = []
    ancestors = []
    for mark in word:
        if mark == '(':
            if ancestors:
                edges.append((ancestors[-1], len(edges)+1))
            ancestors.append(len(edges))
        else:
            ancestors.pop()
    return edges


def drive(edges, x):
    # Schur complement, eliminating in vertex discovery order, root placed last.
    n = len(edges)+1
    a = [[0]*n for _ in range(n)]
    for j in range(n):
        a[j][j] = x
    for i, j in edges:
        a[i-1][i-1] += 1
        a[j-1][j-1] += 1
        a[i-1][j-1] -= 1
        a[j-1][i-1] -= 1
    prev = 1
    for k in range(n-1):
        row = a[k]
        pivot = row[k]
        assert pivot > 0
        for i in range(k+1, n):
            r = a[i]
            for j in range(i, n):
                v, remainder = divmod(pivot*r[j] - row[i]*row[j], prev)
                assert remainder == 0
                r[j] = v
        prev = pivot
    return F(a[-1][-1], prev)


def independent_counts(counts):
    # n*T[n+1] = sum_{j=1..n} (sum_{d|j} d*T[d]) T[n+1-j]
    T = [0, 1]
    for n in range(1, 14):
        s = sum(sum(d*T[d] for d in range(1, j+1) if j%d == 0)*T[n+1-j]
                for j in range(1, n+1))
        assert s%n == 0
        T.append(s//n)
    assert T[2:] == counts


def small(table, compare=None):
    codes = {'()'}
    summary = list(csv.DictReader(table.splitlines()))
    assert [int(r['n']) for r in summary] == list(range(2, 15))
    sizes = []
    out = ['n,a,b,Y2,Y1_a,Y1_b']
    for row in summary:
        n = int(row['n'])
        codes = {canonical(s[:i]+'()'+s[i:]) for s in codes
                 for i, c in enumerate(s) if c == ')'}
        sizes.append(len(codes))
        assert int(row['trees']) == len(codes)
        assert int(row['pairs']) == comb(len(codes), 2)
        buckets = defaultdict(list)
        for code in sorted(codes):
            edges = adjacency(code)
            assert len(edges)+1 == n
            value = drive(edges, 2)
            if compare is not None:
                compare(code, value)
            buckets[value].append(code)
        pairs = 0
        for value, group in buckets.items():
            for a, b in combinations(group, 2):
                ya, yb = (drive(adjacency(s), 1) for s in (a, b))
                assert ya != yb, (a, b)
                out.append(f'{n},{a},{b},{value},{ya},{yb}')
                pairs += 1
        assert pairs == int(row['bucket_pairs'])
        assert all(int(row[what]) == 0 for what in ('nontrivial_classes', 'equal_pairs', 'peak_diff'))
    independent_counts(sizes)
    assert len(out) == 33
    return '\n'.join(out)+'\n'


def folded(t, x):
    # Solve the four level potentials by Cramer's rule using leading minors
    # of a tridiagonal system. Unknowns are ordered from entrance to leaf.
    k, h, m = t
    diag = (x+1+k, x+1+h, x+1+m, x+1)
    def det(start):
        old, cur = 1, diag[start]
        for j in range(start+1, 4):
            old, cur = cur, diag[j]*cur-t[j-1]*old
        return cur
    return 1-F(det(1), det(0))


def unit_banks(hist, rows):
    groups = defaultdict(list)
    for a, b, c in product(range(1, 33), repeat=3):
        groups[a+b+c, a*b+b*c+c*a, a*c*(b-1)].append((a, b, c))
    sizes = Counter(len(v) for v in groups.values())
    assert sizes == {int(r['size']):int(r['groups']) for r in csv.DictReader(hist.splitlines())}
    pending = {t for v in groups.values() for t in combinations(v, 4)}
    assert len(pending) == 57
    results = []
    for row in csv.DictReader(rows.splitlines()):
        q = tuple(tuple(int(row[c+str(i)]) for c in 'klm') for i in range(1,5))
        pending.remove(q)
        roots = [t[0] for t in q]
        raw = [F(1, prod(a-b for b in roots if a != b)) for a in roots]
        scale = -lcm(*(f.denominator for f in raw))
        w = tuple(int(f*scale) for f in raw)
        assert gcd(*w) == 1 and w[0] > 0
        assert w == tuple(int(row['w'+str(i)]) for i in range(1,5))
        for x in range(1, 18):
            # Cross product over four denominators has degree at most 16.
            assert sum(z*folded(t, x) for z, t in zip(w, q)) == 0
        peaks = []
        for sign in (1, -1):
            bank = [(t, abs(z)) for t,z in zip(q,w) if z*sign > 0]
            count = 1+sum(c*(1+k*(1+h*(1+m))) for (k,h,m), c in bank)
            assert count == int(row['n'])
            peaks.append(max(folded(t, 1) for t, _ in bank))
        a, b = peaks
        assert (a,b) == (F(row['A']),F(row['B']))
        assert b > a > F(2,3) and (a+b)/2 == F(row['threshold'])
        assert b/a == F(row['ratio'])
        results.append((count, -b/a, q, w, a, b))
    assert not pending and results == sorted(results)
    assert results[-1][0] == 996656
    largest = min(results, key=lambda r:r[1])
    assert largest[:2] == (11796, -F(581,565))
    return results[0]


if __name__ == '__main__':
    from pathlib import Path
    data = small(Path('counts.csv').read_text())
    Path('rejected.csv').write_text(data)
    print(unit_banks(Path('groups.csv').read_text(), Path('unit.csv').read_text()))
