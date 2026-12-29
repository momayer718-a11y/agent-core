"""Independent arithmetic for the four studies. No imports from the generators."""
import csv
from collections import Counter, defaultdict, deque
from fractions import Fraction as R
from functools import lru_cache
from itertools import combinations, pairwise, permutations, product, accumulate
import json
from math import comb, factorial, lcm
from pathlib import Path
from random import Random

HERE = Path(__file__).resolve().parent


def read(name):
    return (HERE/name).read_text(encoding='utf-8')


def table(name):
    return csv.DictReader(read(name).splitlines(), delimiter='\t')


def vector(text):
    return () if text == '.' else tuple(map(R, text.split(',')))


def link(u, v):
    return tuple(sorted((u, v)))


def linkset(path):
    return tuple(link(u, v) for u, v in pairwise(path))


def square(w):
    return [e for e in combinations(range(w*w), 2)
            if sum(abs(a-b) for a, b in zip(divmod(e[0], w), divmod(e[1], w))) == 1]


def heads(n, es, opened, s, t):
    # Ground the actual drain. Integer fraction-free elimination with
    # determinant-scaled back substitution, one right hand side per solve.
    ids = [u for u in range(n) if u != t]+[t]
    index = {j: i for i, j in enumerate(ids)}
    a = [[0]*(n+1) for _ in ids]
    for e in es:
        i, j = map(index.get, e)
        w = 1+(e in opened)
        a[i][i] += w
        a[j][j] += w
        a[i][j] -= w
        a[j][i] -= w
    a = [row[:n-1]+[0] for row in a[:-1]]
    a[index[s]][-1] = 1
    last = 1
    for k in range(n-2):
        pivot = a[k][k]
        assert pivot > 0
        for i in range(k+1, n-1):
            row, factor = a[i], a[i][k]
            for j in range(k+1, n):
                num = row[j]*pivot-factor*a[k][j]
                assert num % last == 0
                row[j] = num//last
        last = pivot
    d = a[-1][-2]
    assert d > 0
    z = [0]*n
    for i in reversed(range(n-1)):
        rhs = d*a[i][-1]-sum(a[i][j]*z[ids[j]] for j in range(i+1, n-1))
        z[ids[i]], r = divmod(rhs, a[i][i])
        assert not r
    return d, z


def paths(n, es, opened, s, t, targets):
    # Enumerate complete streamlines, not node-by-node mixing histograms.
    d, z = heads(n, es, opened, s, t)
    nexts = [[] for _ in z]
    out, inc = [0]*n, [0]*n
    for e in es:
        i, j = e
        if z[i] < z[j]:
            i, j = j, i
        w = (1+(e in opened))*(z[i]-z[j])
        if w:
            nexts[i].append((j, w, e))
            out[i] += w
            inc[j] += w
    assert all(out[i]-inc[i] == d*((i == s)-(i == t)) for i in range(n))
    hist = {e: [R(0)]*n for e in targets}
    stack = [(s, (), R(1))]
    total = R(0)
    while stack:
        i, seq, weight = stack.pop()
        if i == t:
            total += weight
            for k, e in enumerate(seq):
                if e in hist:
                    hist[e][k] += weight
        else:
            for j, w, e in nexts[i]:
                stack.append((j, seq+(e,), weight*w/out[i]))
    assert total == 1
    answers = {}
    for e, h in hist.items():
        i, j = e
        flow = R((1+(e in opened))*(z[i]-z[j]), d)
        while h and not h[-1]:
            h.pop()
        assert sum(h) == abs(flow)
        p = sum((w*2**k/3**(k+1) for k, w in enumerate(h)), R(0))
        answers[e] = (flow, p, tuple(h))
    return answers


def off_wire(path, s, t):
    return {s, t}.isdisjoint(path)


def pattern(path, s, t, n, es, before=None):
    cable = linkset(path)
    base = before if before is not None else paths(n, es, (), s, t, cable)
    after = paths(n, es, cable, s, t, cable)
    return [base[e]+after[e] for e in cable]


def symbols(x):
    return '=-+'[(x < 0)+2*(x > 0)]


def check_grid():
    es = square(3)
    wires = set()
    for a, b in combinations(range(9), 2):
        y, x = divmod(a, 3)
        z, w = divmod(b, 3)
        steps = [3]*(z-y)+([1] if w >= x else [-1])*abs(w-x)
        for perm in set(permutations(steps)):
            wires.add(tuple(accumulate(perm, initial=a)))
    assert len(wires) == 70
    before = {st: paths(9, es, (), *st, es) for st in permutations(range(9), 2)}
    expected = set(product(wires, before))
    segments = iter(table('grid.tsv'))
    totals = Counter()
    records = []
    for i, row in enumerate(table('grid_routes.tsv'), 1):
        p = tuple(map(int, row['wire'].split(',')))
        s, t = int(row['s']), int(row['t'])
        expected.remove((p, (s, t)))
        assert row['id'] == str(i)
        vals = pattern(p, s, t, 9, es, before[s, t])
        for e, (b, p0, h0, a, p1, h1) in zip(linkset(p), vals):
            r = next(segments)
            assert tuple(map(int, r['wire'])) == p
            assert tuple(int(r[k]) for k in ('s', 't', 'u', 'v')) == (s, t, *e)
            assert (b, a, p0, p1) == tuple(R(r[k]) for k in ('fB', 'fA', 'pB', 'pA'))
            assert (h0, h1) == (vector(r['hB']), vector(r['hA']))
            totals[(symbols(abs(a)-abs(b)), symbols(p1-p0))] += 1
        records.append((row, vals))
    assert not expected and next(segments, None) is None
    assert sum(totals.values()) == 12672 and totals['+', '-'] == 8
    return records


def reachable(es, root):
    links = defaultdict(list)
    for x, y in es:
        links[x].append(y)
        links[y].append(x)
    order = deque([root])
    dist = {root: 0}
    while order:
        x = order.popleft()
        for y in links[x]:
            if y not in dist:
                dist[y] = dist[x]+1
                order.append(y)
    return dist, links


def check_classes():
    labelled = {1: 1}
    for n in range(2, 7):
        labelled[n] = 2**comb(n, 2)-sum(
            comb(n-1, j-1)*labelled[j]*2**comb(n-j, 2) for j in range(1, n))
    rows = list(map(json.loads, read('classes.jsonl').splitlines()))
    masks = set()
    total, sizes = Counter(), Counter()
    for row in rows:
        n = row['n']
        es = tuple(map(tuple, row['edges']))
        assert len(reachable(es, 0)[0]) == n and len(set(es)) == len(es)
        ids = range(n)
        bits = {e: 2**k for k, e in enumerate(combinations(ids, 2))}
        # Relabel only into sorted-degree order. This independently identifies
        # isomorphic classes and counts their automorphisms.
        deg = [sum(i in e for e in es) for i in ids]
        labels = Counter()
        for order in permutations(ids):
            if [deg[i] for i in order] == sorted(deg):
                relabel = {v: k for k, v in enumerate(order)}
                labels[sum(bits[link(relabel[i], relabel[j])] for i, j in es)] += 1
        tag = n, min(labels)
        assert tag not in masks and row['mask'] == sum(bits[e] for e in es)
        masks.add(tag)
        assert row['labelled']*labels[tag[1]] == factorial(n)
        sizes[n] += row['labelled']
        c = {'all': Counter(), 'off': Counter()}
        for s, t in permutations(ids, 2):
            base = paths(n, es, (), s, t, es)
            for e in es:
                b, p0, h0 = base[e]
                a, p1, h1 = paths(n, es, (e,), s, t, [e])[e]
                assert abs(a) >= abs(b) and a*b >= 0
                assert all(sum(h1[:j]) >= sum(h0[:j]) for j in range(1, n))
                assert p1 >= p0
                for name in ['all', 'off'] if off_wire(e, s, t) else ['all']:
                    c[name]['total'] += 1
                    c[name]['F'+symbols(abs(a)-abs(b))] += 1
                    c[name]['p'+symbols(p1-p0)] += 1
                    if abs(a) > abs(b) and p1-p0 > R(1, 48):
                        c[name]['primary'] += 1
        for key in c:
            assert dict(c[key]) == row[key]
        total.update(c['all'])
    assert all(sizes[n] == labelled[n] for n in range(2, 7))
    assert len(masks) == 142 and total['total'] == 31462
    return total


def check_draws():
    pool = square(4)
    data = []
    for start in [710000, 720000, 730000, 740000]:
        rows = list(table(f'fresh{start}.tsv'))
        assert len(rows) == 1024
        for seed, row in enumerate(rows, start):
            rng = Random(seed)
            assert seed == int(row['id'])
            for attempt in range(1, int(row['draws'])+1):
                es = rng.sample(pool, 18)
                assert (len(reachable(es, 0)[0]) == 16) == (attempt == int(row['draws']))
            mask = sum(1 << j for j, e in enumerate(pool) if e in es)
            assert mask == int(row['mask'])
            a, b = sorted(rng.sample(range(16), 2))
            dist, links = reachable(es, b)

            def walk(i):
                if i == b:
                    yield (i,)
                for j in sorted(links[i]):
                    if dist[i] == dist[j]+1:
                        for suffix in walk(j):
                            yield (i,)+suffix

            options = list(walk(a))
            p = options[rng.randrange(len(options))]
            s, t = rng.sample(range(16), 2)
            assert p == tuple(map(int, row['wire'].split(',')))
            assert (s, t) == (int(row['s']), int(row['t']))
            data.append((row, pattern(p, s, t, 16, es)))
    return data


def check_pairs():
    data = []
    pairs = set(product(range(9), repeat=2))
    for row in table('parallel.tsv'):
        a, b = map(int, row['id'].split(','))
        pairs.remove((a, b))
        f0, f1 = R(2, 2+2*a+b), R(4, 4+2*a+b)
        assert row['wire'] == '1,2,3' and row['s'] == '0' and row['t'] == '4'
        data.append((row, [(f0, f0*k, (), f1, f1*k, ()) for k in (R(2, 9), R(4, 27))]))
    assert not pairs
    return data


# Inclusion-exclusion over boxes that receive FEWER than a given threshold.
# w[j] counts strings of j particles in such boxes alone.
BIN = [[comb(n, j) for j in range(n+1)] for n in range(49)]


@lru_cache(maxsize=None)
def independent_law(ps):
    m = len(ps)
    if not all(ps):
        return R(0), R(1), R(1)
    d = lcm(*(p.denominator for p in ps))
    mass = [int(p*d) for p in ps]
    total = d**48
    if m == 1:
        p = ps[0]
        risk = [(1-p)**48, 48*p*(1-p)**47]
        assert sum(risk) <= 1
        return 48*p, risk[0], sum(risk)
    assert sum(mass) <= d
    powers = [[b**i for i in range(48//m)] for b in mass]
    tails = []
    for k in range(1, 48//m+1):
        favorable = total
        stack = [(0, -1, [1], d)]
        while stack:
            i, sg, w, left = stack.pop()
            for j in range(i, m):
                rest = left-mass[j]
                new = [0]*(len(w)+k-1)
                for r, x in enumerate(w):
                    for z in range(k):
                        new[r+z] += x*powers[j][z]*BIN[r+z][z]
                # Sum over all other, unconstrained, particle positions.
                value = 0
                for r, x in enumerate(new):
                    value = value*rest+BIN[48][r]*x
                favorable += sg*value*rest**(49-len(new))
                if j+1 < m:
                    stack.append((j+1, -sg, new, rest))
        assert 0 <= favorable <= total and (not tails or favorable <= tails[-1])
        tails.append(favorable)
    return R(sum(tails), total), 1-R(tails[0], total), 1-R(tails[1], total)


def rounded(txt, exact):
    assert len(txt.partition('.')[2]) == 12
    diff = abs(R(txt)-exact)
    assert diff*2*10**12 <= 1
    if diff*2*10**12 == 1:
        assert abs(R(txt)) > abs(exact)


def route_audit(data, compare=None):
    checks = Counter()
    for row, vals in data:
        b, ps, _, a, qs, _ = zip(*vals)
        path = tuple(map(int, row['wire'].split(',')))
        off = off_wire(path, int(row['s']), int(row['t']))
        assert int(row['off']) == int(off) and int(row['m']) == len(vals) == len(path)-1
        if 'pB' in row:
            assert (b, a, ps, qs) == tuple(vector(row[k]) for k in ('fB', 'fA', 'pB', 'pA'))
        ex0, r0, _ = independent_law(tuple(sorted(ps)))
        ex1, _, r1 = independent_law(tuple(sorted(qs)))
        if compare:
            assert compare(ps) == independent_law(tuple(sorted(ps)))
            assert compare(qs) == independent_law(tuple(sorted(qs)))
        dl = (2+ex1)-(3+ex0)
        assert symbols(dl) == row['signL'] and symbols(r1-r0) == row['signRisk']
        for col, value in zip(('DL', 'riskB', 'riskA'), (dl, r0, r1)):
            rounded(row[col], value)
        if 'exactDL' in row:
            assert tuple(R(row[k]) for k in ('exactDL', 'exactB', 'exactA')) == (dl, r0, r1)
        long = [2+48*j > 3+48*i for i, j in zip(ps, qs)]
        water = [abs(i) < abs(j) for i, j in zip(b, a)]
        assert int(row['long']) == sum(long)
        assert int(row['primary']) == sum(x and y for x, y in zip(long, water))
        assert int(row['water_only']) == sum(x and p > q for x, p, q in zip(water, ps, qs))
        assert int(row['risk_edges']) == sum(
            good and independent_law((p,))[1] < independent_law((q,))[2]
            for good, p, q in zip(long, ps, qs))
        assert dl <= 0 or any(long)
        checks['cases'] += 1
        checks['up'] += dl > 0
        checks['off_multi_up'] += off and len(path) > 2 and dl > 0
        checks['all_gain_but_down'] += all(long) and dl < 0
    return dict(checks)


def check_detours():
    chain, bundle = 0, 0
    x = R(2, 3)
    cover = {(l, k) for l in range(3, 9) for k in range(l+1, 25)}
    for row in table('chains.tsv'):
        l, k = int(row['L']), int(row['K'])
        cover.remove((l, k))
        assert int(row['order']) == l+4*k+3
        assert int(row['size']) == l+4*k+5
        assert row['dirs'] == '+'*16 and row['expanded'] == '1'
        delta = R(row['FA'])-R(row['FB'])
        assert delta > 0
        factor = ((l-k)*x**2+(k+3)*x**l+(k*l+2*k+l)*x**(k+2))/(k*l+2*k+2*l+3)
        assert factor*delta/3 == R(row['pA'])-R(row['pB'])
        for g, col in enumerate('BA', 1):
            sa, ba, au, uv, vt, su, sb, bv = vector(row['j'+col])
            assert min(sa, ba, au, uv, vt, su, sb, bv) > 0
            assert sa+su+sb == vt == 1 and sa+ba == au and au+su == uv and sb == ba+bv
            assert sa+au == l*su and k*sb+ba == sa and ba+au+uv/g == 3*k*bv
            assert R(row['p'+col]) == (sa*x**2+su*x**l+ba*x**(k+2))/3
            assert uv == R(row['F'+col])
        chain += 1
    assert not cover
    levels = {*range(10), 12, 32, 64}
    for row in table('bundles.tsv'):
        depth = int(row['depth'])
        levels.remove(depth)
        h = 2*depth+2
        assert int(row['length']) == h and int(row['expanded']) == int(depth <= 7)
        assert row['dirs'] == '+++-++++++++++++'
        nv, ne, tv, te = 1, 2, 0, 1
        for _ in range(depth):
            nv, ne = 2*(nv+2), 2*(ne+2)
            tv, te = 3*(tv+2), 3*(te+2)
        assert (int(row['order']), int(row['size'])) == (15+nv+tv, 15+ne+te)
        for g, col in enumerate('BA', 1):
            f = R(88*g, 118*g+43)
            z = R(6-4*g, 118*g+43)
            w, j = (f+z)/3, (2*f-z)/3
            y = w+z
            assert vector(row['j'+col]) == (y, z, j, f, 1, 1-f, w, 1-y)
            assert R(row['F'+col]) == f
            if g == 1:
                value = (z*x**10+(1-y)*x**(h+1))*j/(j+1-f)+w*x**(h+8)
            else:
                value = j*x**(h+1)+y*x**(h+8)-z*x**(2*h+1)
            assert R(row['p'+col]) == value/3
        bundle += 1
    assert not levels
    return chain, bundle


if __name__ == '__main__':
    print('detours', check_detours(), flush=True)
    print('single opening', check_classes(), flush=True)
    for collect in (check_grid, check_pairs, check_draws):
        print(collect.__name__, route_audit(collect()), flush=True)
