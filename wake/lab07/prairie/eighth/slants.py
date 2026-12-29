"""All-real resistance cells on the diamond. Prices and gaps are in sixths."""
from itertools import product
from collections import Counter
from diamond import tsv

FAR = 10**6             # sentinel outside all finite costs for 2 <= H <= 12
HEAD = 'H q dim'
COUNTS = ('cells reject admit cuts miss lost only mixed less more both hit '
          'all4 clean fail1 nofix fail1all nofixall late_exact pair pair_clean')
EXAMPLE = 'event H q dim u6 v6 phase start beta clean intact lo6 hi6 prices'


def fractions():
    """One point per relative order including coincidences."""
    seen = set()
    for i, j in product(range(6), repeat=2):
        fs = [0, 3, i, j, -i % 6, -j % 6]
        ordered = sorted(set(fs))
        key = tuple(ordered.index(a) for a in fs)
        if key not in seen:
            seen.add(key)
            yield i, j, (len(ordered)-2)//2
    assert len(seen) == 24


def cells(H):
    reps = list(fractions())
    for i, j in product(range(-3*H+2, 3*H-1), repeat=2):
        for f, g, dim in reps:
            u, v = 6*i+f, 6*j+g
            if min(u, v) <= 6*H and max(u, v) >= -6*H and abs(u-v) <= 12*(H-1):
                yield u, v, dim


def before(H, q, u, v):
    """Until a violation, every choice is straight and each side has equal ribs."""
    a = b = H
    seen = {}
    clean = True
    while (a, b) not in seen:
        if a == 0 or b == 0:
            # One side survives. If q > 1 it fills, otherwise it stays put.
            if q > 1:
                a, b = (H if a else 0), (H if b else 0)
            return [(a, b, a, b, H)], clean
        seen[a, b] = len(seen)
        U, V = u+6*(b-a), v+6*(a-b)
        gap = max(min(U, V), -max(U, V))
        if gap > 6*H:
            return [], False
        clean &= U != V and gap != 6*H
        if U >= V:
            a, b = min(a+q-1, H), b-1
        else:
            a, b = a-1, min(b+q-1, H)
    return [(s, t, s, t, H) for s, t in list(seen)[seen[a, b]:]], clean


def run(H, q, u, v, initial, fixed=None):
    """Stop at the first zero of x or the first repeat. Also bound a static replay."""
    a, b, c, d, x = initial
    seen, record = {}, []
    high = FAR
    ever = False
    while x:
        h = a, b, c, d, x
        if h in seen:
            loop = record[seen[h]:]
            assert ever
            kind = 'mixed' if any(row[1] in 'LR' for row in loop) else 'only'
            return kind, record, loop, high
        seen[h] = len(record)
        U = (u+6*(b-a) if a and b else FAR if a else -FAR)
        V = (v+6*(c-d) if c and d else FAR if d else -FAR)
        fee = x*6 if fixed is None else fixed
        if U >= V:
            straight, gap = 'L', max(V, -U)
        else:
            straight, gap = 'R', max(U, -V)
        if gap > fee:
            high = min(gap, high)
            ever = True
            route = 'P' if U > fee else 'Q'
        else:
            route = straight
        record.append((h, route, gap, gap == fee or (gap <= fee and U == V)))
        a = min(a+q-1, H) if route in 'LP' else (a-1 if a else 0)
        b = min(b+q-1, H) if route in 'RQ' else (b-1 if b else 0)
        c = min(c+q-1, H) if route in 'LQ' else (c-1 if c else 0)
        d = min(d+q-1, H) if route in 'RP' else (d-1 if d else 0)
        x = min(x+q-1, H) if route in 'PQ' else x-1
    return 'lost' if ever else 'miss', record, [], high


def intervals(H, q, u, v, h):
    """For the left endpoint k, the same history holds up to its first upper bound."""
    k = 0
    while k < FAR:
        kind, _, loop, hi = run(H, q, u, v, h, k)
        assert hi > k
        yield k, hi, kind, bool(loop and all(loop[0][0]))
        k = hi


def controls(H, q, u, v, h, intact):
    kind, _, loop, _ = run(H, q, u, v, h, 6)
    fail1 = kind != 'mixed'
    fail1all = intact and (fail1 or not all(loop[0][0]))
    if not (fail1 or fail1all):
        return False, False, False, False
    alt = [full for _, _, w, full in intervals(H, q, u, v, h) if w == 'mixed']
    return fail1, not alt, fail1all, intact and not any(alt)


def probes(loop):
    lo = min(h[4]*6 for h, *_ in loop)
    hi = max(h[4]*6 for h, *_ in loop)
    less = more = False
    left, right = 0, FAR
    enters, avoids = set(), set()
    for h, step, gap, tie in loop:
        if step in 'PQ':
            right = min(right, gap)
            less |= gap < hi
            enters.add(h[:4])
        else:
            left = max(left, gap)
            if gap < h[4]*6:
                # Even if the straight routes tie, they may both beat the crossing.
                avoids.add(h[:4])
                more |= gap > lo
    return less, more, left, right, bool(enters & avoids)


def scan(H, q):
    totals = [Counter() for _ in range(3)]
    examples = {}
    for u, v, dim in cells(H):
        t = totals[dim]
        t['cells'] += 1
        phases, pre_clean = before(H, q, u, v)
        if not phases:
            t['reject'] += 1
            continue
        t['admit'] += 1
        t['cuts'] += len(phases)
        for phase, h in enumerate(phases):
            if not all(h):
                t['miss'] += 1
                continue
            kind, data, loop, _ = run(H, q, u, v, h)
            t[kind] += 1
            if kind != 'mixed':
                continue
            less, more, lower, upper, pair = probes(loop)
            if not (less or more):
                assert not pair
                continue
            intact = all(loop[0][0])
            clean = pre_clean and not any(z[3] for z in data)
            fail1, nofix, fail1all, nofixall = controls(H, q, u, v, h, intact)
            flags = dict(less=less, more=more, both=less and more, hit=True,
                         all4=intact, clean=clean, fail1=fail1, nofix=nofix,
                         fail1all=fail1all, nofixall=nofixall,
                         late_exact=lower < upper, pair=pair, pair_clean=pair and clean)
            for key, yes in flags.items():
                if not yes:
                    continue
                t[key] += 1
                if (key, dim) not in examples:
                    word = ''.join(z[1] for z in data)
                    word = word[:-len(loop)] + '|' + word[-len(loop):]
                    parts = []
                    for k, end, what, full in intervals(H, q, u, v, h):
                        if what == 'mixed':
                            parts.append(f'{k}-{end}' + ('f' if full else ''))
                    examples[key, dim] = (
                        key, H, q, dim, u, v, phase, ','.join(map(str, h)), word,
                        int(clean), int(intact), lower, upper, ','.join(parts) or '-')
    for t in totals:
        assert t['admit'] + t['reject'] == t['cells']
        assert sum(t[s] for s in ('miss', 'lost', 'mixed', 'only')) == t['cuts']
        assert t['hit'] == t['less'] + t['more'] - t['both']
    return totals, list(examples.values())


def tables(progress=None):
    count, cases = [], []
    for H in range(2, 13):
        for q in range(1, H+1):
            totals, sample = scan(H, q)
            count.extend((H, q, dim, *(t[s] for s in COUNTS.split()))
                         for dim, t in enumerate(totals))
            cases.extend(sample)
        if progress:
            progress(H)
    return {'cells.tsv': tsv(HEAD+' '+COUNTS, count), 'examples.tsv': tsv(EXAMPLE, cases)}


if __name__ == '__main__':
    for name, blob in tables().items():
        print(name, len(blob.splitlines())-1, 'rows')
