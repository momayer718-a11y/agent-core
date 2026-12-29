"""Stress tests with an isolated opening. Exact series reduction and full lifts."""
from collections import Counter, defaultdict
from fractions import Fraction as R
from itertools import pairwise
from water import edge, Q, N, dump, sign

S, T, U, V, A, W = range(6)  # W is named b in the chain test.
TARGET = (U, V)


def chains(L, K):
    # (start, end, resistance, distance)
    return [(S, A, 1, 1), (W, A, 1, 1), (A, U, 1, 1), (U, V, 1, 1),
            (V, T, 1, 1), (S, U, L, L), (S, W, K, K), (W, V, 3*K, 3*K)]


def bundles(d):
    h = 2*d+2
    return [(S, W, 8, 8), (W, A, 1, 1), (A, U, 1, 1), (U, V, 1, 1),
            (V, T, 1, 1), (A, V, 2, 2), (W, U, 2, h), (S, A, 2, h)]


def lift(parts, depth=None):
    links = []
    n = 6

    def fresh():
        nonlocal n
        n += 1
        return n-1

    def chain(i, j, length):
        for a, b in pairwise([i]+[fresh() for _ in range(length-1)]+[j]):
            links.append((a, b, 1, 1))

    def split(i, j, d, m):
        if not d:
            chain(i, j, 2 if m == 2 else 1)
        else:
            for _ in range(m):
                a, b = fresh(), fresh()
                chain(i, a, 1)
                split(a, b, d-1, m)
                chain(b, j, 1)

    for u, v, r, length in parts:
        if depth is not None and (u, v) == (W, U):
            split(u, v, depth, 2)
        elif depth is not None and (u, v) == (S, A):
            z = fresh()
            split(u, z, depth, 3)
            chain(z, v, 1)
        else:
            assert r == length
            chain(u, v, length)
    degree = Counter(i for a, b, _, _ in links for i in (a, b))
    assert len(degree) == n and max(degree.values()) <= 4
    assert all(a != b for a, b, _, _ in links)
    assert len({edge(a, b) for a, b, _, _ in links}) == len(links)
    return links, n, len(links), max(degree.values())


def solve(parts, gain):
    # Eliminate every vertex other than s and t, retaining how to restore
    # its potential. Internal vertices of each lifted bundle go first.
    n = 1+max(max(u, v) for u, v, _, _ in parts)
    adj = [defaultdict(R) for _ in range(n)]
    c = [R(gain if (u, v) == TARGET else 1, r) for u, v, r, _ in parts]
    for (u, v, _, _), g in zip(parts, c):
        adj[u][v] += g
        adj[v][u] += g
    records = []
    for k in range(n-1, 1, -1):
        row = adj[k]
        assert k < 6 or len(row) == 2
        total = sum(row.values())
        records.append((k, row, total))
        for i, a in row.items():
            del adj[i][k]
            for j, b in row.items():
                if i != j:
                    adj[i][j] += a*b/total
    p = [1/adj[S][T], R(0)] + [None]*(n-2)
    for k, row, total in reversed(records):
        p[k] = sum(w*p[i] for i, w in row.items())/total

    outgoing = [[] for _ in p]
    out, inc = [R(0)]*n, [R(0)]*n
    signed = []
    for (u, v, _, length), g in zip(parts, c):
        f = g*(p[u]-p[v])
        signed.append(f)
        if f < 0:
            u, v, f = v, u, -f
        if f:
            outgoing[u].append((v, length, f))
            out[u] += f
            inc[v] += f
    mass = [defaultdict(R) for _ in p]
    mass[S][0] = R(1)
    result = {}
    x = 1-Q
    captured = R(0)
    for u in sorted(range(n), key=p.__getitem__, reverse=True):
        assert out[u]-inc[u] == (u == S)-(u == T)
        assert sum(mass[u].values()) == inc[u]+(u == S)
        for v, length, f in outgoing[u]:
            for k, z in mass[u].items():
                h = z*f/out[u]
                mass[v][k+length] += h
                captured += h*(x**k-x**(k+length))
                if (u, v) == TARGET:
                    result[k] = h
    assert captured + sum(z*x**k for k, z in mass[T].items()) == 1
    assert sum(result.values()) == p[U]*gain-p[V]*gain > 0
    prob = Q*sum(z*x**k for k, z in result.items())
    return {'flow': sum(result.values()), 'prob': prob, 'h': result,
            'currents': signed, 'heads': p[:6]}


def check(compact, explicit):
    for k in ['flow', 'prob', 'h', 'heads']:
        assert compact[k] == explicit[k]
    assert all(f > 0 for f in explicit['currents']) == all(f > 0 for f in compact['currents'])


def item(value):
    return (','.join(map(str, value['currents'])),
            ','.join(f'{k}:{x}' for k, x in sorted(value['h'].items())),
            value['flow'], value['prob'])


def describe(parts, full):
    a, b = [solve(parts, g) for g in (1, 2)]  # a before, b after
    if full:
        for g, val in enumerate((a, b), 1):
            check(val, solve(full, g))
    delta = b['prob']-a['prob']
    life = N*delta-1
    code = sign(b['flow']-a['flow'])+sign(delta)+sign(life)
    directions = ''.join(sign(x)+sign(y) for x, y in zip(a['currents'], b['currents']))
    return code, directions, (*item(a), *item(b), life, b['prob']/a['prob'])


def line(*row):
    return '\t'.join(map(str, row))


def generate():
    header = ('order', 'size', 'deg', 'expanded', 'code', 'dirs', 'jB', 'hB', 'FB',
              'pB', 'jA', 'hA', 'FA', 'pA', 'DL', 'ratio')
    c_tab = [line('L', 'K', *header)]
    b_tab = [line('depth', 'length', *header)]
    a_count, b_count = Counter(), Counter()
    c_dirs, b_dirs = Counter(), Counter()
    loss, cuts = [], []
    for L in range(3, 9):
        for K in range(L+1, 25):
            parts = chains(L, K)
            full, n, m, degree = lift(parts)
            code, dirs, row = describe(parts, full)
            c_tab.append(line(L, K, n, m, degree, 1, code, dirs, *row))
            c_dirs[dirs] += 1
            a_count[code] += 1
            if code[:2] == '+-' and dirs == '+'*16:
                loss.append([n, L, K])
    for d in [*range(10), 12, 32, 64]:
        parts = bundles(d)
        # Edge and vertex counts from parallel replacement recurrences.
        m = 8+1+1+1+1+2+(6*2**d-4)+(4*3**d-3)+1
        n = 6+7+1+(5*2**d-4)+(3*3**d-3)+1
        full = None
        if d <= 7:
            full, a, b, degree = lift(parts, d)
            assert (a, b) == (n, m)
        else:
            degree = 4
        code, dirs, row = describe(parts, full)
        b_tab.append(line(d, 2*d+2, n, m, degree, int(full is not None), code, dirs, *row))
        b_dirs[dirs] += 1
        b_count[code] += 1
        if code[:2] == '+-':
            cuts.append(d)
    stats = {'chains': a_count, 'chains_dirs': c_dirs,
             'smallest': min(loss, default=None), 'bundles': b_count,
             'bundles_dirs': b_dirs, 'bundle_losses': cuts}
    return {'chains.tsv': '\n'.join(c_tab)+'\n', 'bundles.tsv': '\n'.join(b_tab)+'\n',
            'detours.json': dump(stats)}


if __name__ == '__main__':
    print(generate()['detours.json'], end='')
