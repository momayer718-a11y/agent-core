"""One pipe versus its neighbours. All connected simple graphs on 2..6 vertices."""
from collections import Counter
from itertools import combinations, permutations, accumulate
from fractions import Fraction as R
import json

from water import (edge, mesh, trace, inverse, route, deposited, N, dump,
                   series, sign, shortest)


def connected(n, es):
    reach = {0}
    for _ in range(n-1):
        new = {v for u, v in es if u in reach} | {u for u, v in es if v in reach}
        if not new-reach:
            break
        reach |= new
    return len(reach) == n


def graphs(n):
    possible = list(combinations(range(n), 2))
    bits = {e: 1 << j for j, e in enumerate(possible)}
    perms = list(permutations(range(n)))
    seen = set()
    for mask in range(1 << len(possible)):
        if mask in seen or mask.bit_count() < n-1:
            continue
        edges = tuple(e for e in possible if bits[e] & mask)
        if not connected(n, edges):
            continue
        orbit = {sum(bits[edge(p[u], p[v])] for u, v in edges) for p in perms}
        assert min(orbit) == mask and not seen.intersection(orbit)
        seen.update(orbit)
        yield mask, edges, len(orbit)


def grid_probes():
    es = mesh(3, 3)
    e = (1, 2)
    probes = {}
    for path, s, t in [((0, 1, 2, 5), 4, 2), ((1, 2, 5), 0, 8)]:
        cable = trace(path)
        for own, rest in [(0, 0), (1, 0), (0, 1), (1, 1)]:
            opened = [j for j in cable if (own if j == e else rest)]
            f, h = route(es, opened, inverse(9, es, opened), s, t)
            key = ''.join(map(str, path))+f' {s}{t} {own}{rest}'
            probes[key] = [str(f[e]), series(h[e]), str(deposited(h[e]))]

    def signature(path, s, t, b):
        return min(path, path[::-1]), s, t, b

    failures = set()
    for path in shortest(9, es):
        a = trace(path)
        mat, origin = inverse(9, es, a), inverse(9, es, ())
        for s, t in permutations(range(9), 2):
            f0, h0 = route(es, (), origin, s, t)
            f1, h1 = route(es, a, mat, s, t)
            for b in a:
                if abs(f1[b]) > abs(f0[b]) and deposited(h1[b]) < deposited(h0[b]):
                    failures.add(signature(path, s, t, b))
    p = tuple(range(9))
    orbit = set()
    for _ in range(4):
        for q in (p, tuple(3*(v//3)+2-v%3 for v in p)):
            orbit.add(signature((q[0], q[1], q[2], q[5]), q[4], q[2], edge(q[1], q[2])))
        p = tuple(3*(v % 3)+2-v//3 for v in p)
    return {'f_h_p': probes, 'orbit': sorted(orbit),
            'outside_orbit': sorted(failures-orbit), 'missing': sorted(orbit-failures)}


def audit(n, mask, es, first):
    st = list(permutations(range(n), 2))
    old = inverse(n, es, ())
    baseline = {k: route(es, (), old, *k) for k in st}
    counts = {'all': Counter(), 'off': Counter()}
    for e in es:
        widened = inverse(n, es, [e])
        u, v = e
        resistance = old[u][u]+old[v][v]-2*old[u][v]
        for s, t in st:
            f0, h0 = baseline[s, t]
            f1, h1 = route(es, [e], widened, s, t)
            assert f1[e] == 2*f0[e]/(1+resistance)
            a, b = h0[e], h1[e]
            d = [(b[j] if j < len(b) else 0)-(a[j] if j < len(a) else 0)
                 for j in range(max(len(a), len(b)))]
            df = abs(f1[e])-abs(f0[e])
            dp = deposited(b)-deposited(a)
            assert sum(d) == df
            checks = {
                'total': True,
                'F'+sign(df): True,
                'p'+sign(dp): True,
                'reverse': f0[e]*f1[e] < 0,
                'primary': df > 0 and N*dp > 1,
                'prefix_loss': any(j < 0 for j in accumulate(d)),
                'lead_loss': next((j for j in d if j), 0) < 0,
                'more_water_less_grain': df > 0 and dp < 0,
            }
            for kind, yes in checks.items():
                if not yes:
                    continue
                counts['all'][kind] += 1
                if s not in e and t not in e:
                    counts['off'][kind] += 1
                if kind not in first:
                    first[kind] = dict(n=n, mask=mask, edges=es, e=e, s=s, t=t,
                                       f=[str(f0[e]), str(f1[e])],
                                       h=[series(a), series(b)], dp=str(dp))
    assert counts['all']['total'] == n*(n-1)*len(es)
    assert counts['off']['total'] == (n-2)*(n-3)*len(es)
    return counts


def generate():
    summary = {'grid': grid_probes(), 'first': {}, 'by_order': {}}
    rows = []
    for n in range(2, 7):
        stats = {'all': Counter(), 'off': Counter(), 'graphs': 0, 'labelled': 0}
        for mask, edges, size in graphs(n):
            counts = audit(n, mask, edges, summary['first'])
            stats['graphs'] += 1
            stats['labelled'] += size
            for k in counts:
                stats[k].update(counts[k])
            rows.append(json.dumps(dict(n=n, mask=mask, edges=edges,
                                        labelled=size, **counts), sort_keys=True))
        summary['by_order'][n] = stats
    return {'isolated.json': dump(summary), 'classes.jsonl': '\n'.join(rows)+'\n'}


if __name__ == '__main__':
    print(generate()['isolated.json'], end='')
