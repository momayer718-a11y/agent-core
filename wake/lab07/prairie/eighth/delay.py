"""Independent search by whole path costs and symbolic fixed-price branches."""
from collections import Counter, defaultdict
from itertools import product
from functools import cache
from csv import DictReader
from pathlib import Path
from diamond import tsv
from slants import fractions

INF = 10**6
ROOT = Path(__file__).resolve().parent


@cache
def updates(H, q):
    return ([0]+[min(H, i+q-1) for i in range(1, H+1)], [0]+list(range(H)))


def step(h, route, plus, minus):
    a, b, c, d, x = h
    if route == 'L':
        return plus[a], minus[b], plus[c], minus[d], minus[x]
    if route == 'R':
        return minus[a], plus[b], minus[c], plus[d], minus[x]
    if route == 'P':
        return plus[a], minus[b], minus[c], plus[d], plus[x]
    return minus[a], plus[b], plus[c], minus[d], plus[x]


def quote(h, u, v):
    # Subtract the common r_a + r_d. Sixth units. No x fee yet.
    a, b, c, d, _ = h
    L = 6*(a+c)+v if a and c else INF
    R = 6*(b+d)+u if b and d else INF
    P = 6*(a+d) if a and d else INF
    Q = 6*(b+c)+u+v if b and c else INF
    j = L if L <= R else R
    k = P if P <= Q else Q
    gap = INF if j == INF else -INF if k == INF else j-k
    return ('L' if L <= R else 'R'), ('P' if P <= Q else 'Q'), gap, L == R


def history(H, q, u, v, h, active=False, price=None):
    plus, minus = updates(H, q)
    seen, word, gap = {}, [], []
    clean = True
    while h[4] and h not in seen:
        seen[h] = len(word)
        bypass, cross, D, same = quote(h, u, v)
        k = 6*h[4] if price is None else price
        route = cross if D > k else bypass
        if active and D > k:
            return None
        clean &= (D > k or (D < k and not same))
        word.append(route)
        gap.append(D)
        h = step(h, route, plus, minus)
        if active:
            h = h[:4]+(H,)
    return list(seen), ''.join(word), gap, seen.get(h, -1), clean


def bands(H, q, u, v, start):
    """Split all prices at once. A node carries the number of past straight days."""
    plus, minus = updates(H, q)

    def visit(h, low, high, seen, n):
        while h[4] and h not in seen:
            seen[h] = n
            straight, cross, D, _ = quote(h, u, v)
            if low < D < high:
                yield from visit(step(h, cross, plus, minus), low, D, seen.copy(), n)
                low = D
            if D <= low:
                n += 1
                h = step(h, straight, plus, minus)
            else:
                h = step(h, cross, plus, minus)
        if not h[4]:
            kind = 'X'
        elif n == seen[h]:
            kind = 'O'
        else:
            kind = 'F' if all(h) else 'M'
        yield low, high, kind

    yield from visit(start, 0, INF, {}, 0)


def detect(tr):
    states, word, margins, mu, clean = tr
    if mu == -1:
        return ('lost' if 'P' in word or 'Q' in word else 'miss'), ()
    if 'L' not in word[mu:] and 'R' not in word[mu:]:
        return 'only', ()
    slopes = states[mu:]
    xs = [h[4]*6 for h in slopes]
    lo, hi = min(xs), max(xs)
    less = more = False
    xs_in, xs_out = set(), set()
    for h, D in zip(slopes, margins[mu:]):
        if h[4]*6 < D:
            xs_in.add(h[:4])
            less |= hi > D
        if h[4]*6 > D:
            xs_out.add(h[:4])
            more |= lo < D
    return 'mixed', (less, more, bool(xs_in & xs_out))


def groups(H):
    """Integer-fee equivalence groups. The full signed fractional order is
    needed only when looking for a non-integer replacement."""
    classes = defaultdict(list)
    for f, g, dim in fractions():
        classes[(f == 0, g == 0, (f > g)-(f < g))].append((f, g, dim))
    assert len(classes) == 6
    for i in range(2-3*H, 3*H-1):
        for j in range(max(2-3*H, i-2*H+2), min(3*H-1, i+2*H-1)):
            for points in classes.values():
                u, v = 6*i+points[0][0], 6*j+points[0][1]
                if min(u, v) <= 6*H and max(u, v) >= -6*H and abs(u-v) <= 12*(H-1):
                    yield [(6*i+f, 6*j+g, dim) for f, g, dim in points]


def required(H, q, summary):
    """Regroup the entire second domain. Retain every nofix case."""
    tally = [Counter() for _ in range(3)]
    raw = []
    for group in groups(H):
        u, v, _ = group[0]
        pre = history(H, q, u, v, (H,)*5, active=True)
        marks = ['cells']
        if pre is None:
            marks.append('reject')
        else:
            marks.append('admit')
            for phase, h in enumerate(pre[0][pre[3]:]):
                marks.append('cuts')
                tr = history(H, q, u, v, h)
                kind, how = detect(tr)
                marks.append(kind)
                if not how or not any(how[:2]):
                    continue
                less, more, pair = how
                clean = pre[4] and tr[4]
                marks.append('hit')
                if less:
                    marks.append('less')
                if more:
                    marks.append('more')
                if less and more:
                    marks.append('both')
                if all(tr[0][-1]):
                    marks.append('all4')
                if clean:
                    marks.append('clean')
                if pair:
                    marks.append('pair')
                    if clean:
                        marks.append('pair_clean')
                ctrl = history(H, q, u, v, h, price=6)
                ok = ctrl[3] >= 0 and ('L' in ctrl[1][ctrl[3]:] or 'R' in ctrl[1][ctrl[3]:])
                if all(tr[0][-1]) and not (ok and all(ctrl[0][-1])):
                    marks.append('fail1all')
                if not ok:
                    marks.append('fail1')
                    for a, b, dim in group:
                        if not any(z in 'FM' for _, _, z in bands(H, q, a, b, h)):
                            tally[dim]['nofix'] += 1
                            raw.append((H, q, dim, a, b, phase, h, clean))
        for _, _, dim in group:
            tally[dim].update(marks)
    for dim, t in enumerate(tally):
        ref = summary[H, q, dim]
        for col in ref:
            if col not in ('H', 'q', 'dim', 'nofixall', 'late_exact'):
                assert int(ref[col]) == t[col], (H, q, dim, col, t[col], ref[col])
    return sorted(raw)


def compact(ranges):
    return ','.join(f'{p}-{s}' for p, s in ranges) or '-'


def unite(parts):
    out = []
    for i, j in parts:
        if out and out[-1][1] == i:
            out[-1] = out[-1][0], j
        else:
            out.append((i, j))
    return out


def intersection(a, b):
    return [(max(i, k), min(j, l)) for i, j in a for k, l in b if max(i, k) < min(j, l)]


def detail(H, q, dim, u, v, phase, h, clean):
    tr = history(H, q, u, v, h)
    states, word, D, mu, _ = tr
    assert mu >= 0
    passes = []
    allmix, allsurv, allfull = [(0, INF)], [(0, INF)], [(0, INF)]
    for day, z in enumerate(states):
        regions = list(bands(H, q, u, v, z))
        assert regions[0][0] == 0 and regions[-1][1] == INF
        assert all(a[1] == b[0] for a, b in zip(regions, regions[1:]))
        alive = unite((i, j) for i, j, s in regions if s != 'X')
        mixed = unite((i, j) for i, j, s in regions if s in 'FM')
        full = unite((i, j) for i, j, s in regions if s == 'F')
        passes.append('F' if full else 'M' if mixed else 'O' if alive else 'X')
        if day >= mu:
            allmix = intersection(allmix, mixed)
            allsurv = intersection(allsurv, alive)
            allfull = intersection(allfull, full)
    assert passes[0] in 'XO'
    first = next((i for i, p in enumerate(passes) if p in 'FM'), -1)
    broken = next((i for i, z in enumerate(states) if not all(z)), -1)
    loops = passes[mu:]
    laps = passes + loops
    reversal = int(any(i in 'FM' and j not in 'FM' for i, j in zip(laps, laps[1:])))
    exact = max([0]+[m for m, s in zip(D[mu:], word[mu:]) if s in 'LR']) < min(
        m for m, s in zip(D[mu:], word[mu:]) if s in 'PQ')
    pair = detect(tr)[1][2]
    return (H, q, dim, u, v, phase, ','.join(map(str, h)), int(clean),
            word[:mu]+'|'+word[mu:], ''.join(passes[:mu])+'|'+''.join(loops),
            broken, first, reversal, compact(allsurv), compact(allmix), compact(allfull),
            int(exact), int(pair))


HEADER = ('H q dim u6 v6 phase start clean beta possible broken first reversal '
          'common_alive common_mix common_full exact pair')


def table(progress=None):
    with (ROOT/'cells.tsv').open() as f:
        summary = {(int(z['H']), int(z['q']), int(z['dim'])): z for z in DictReader(f, delimiter='\t')}
    result = []
    for H in range(2, 13):
        for q in range(1, H+1):
            result.extend(detail(*args) for args in required(H, q, summary))
        if progress:
            progress(H, len(result))
    assert len(result) == 1196
    return tsv(HEADER, result)


if __name__ == '__main__':
    print(table().count('\n')-1, 'cases')
