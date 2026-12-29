"""Item 5 independently via marked untouched ends and permutation cycle counts."""
from collections import Counter
from fractions import Fraction
from itertools import combinations, product
from math import comb, factorial, prod


def marked(n, times):
    # For each set of protected ends count only words avoiding all of it.
    # c counts current pairs with both ends protected. h counts through pairs.
    totals = {t: Counter() for t in times}
    top = max(times)
    for a, b in product(range(n+1), repeat=2):
        states = {}
        for c in range(max(0, a+b-n), min(a, b)+1):
            states[n, c] = comb(n, c)*comb(n-c, a-c)*comb(n-a, b-c)
        for t in range(top+1):
            if t in totals:
                for (h, c), w in states.items():
                    totals[t][h, a+b] += w
            new = Counter()
            for (h, c), w in states.items():
                ok = (n-a)*(n-b)-(n-a-b+c)
                drop = (h-a)*(h-b)-(h-a-b+c)
                meet = (a-c)*(b-c)
                assert 0 <= meet <= drop <= ok
                if ok > drop:
                    new[h, c] += w*(ok-drop)
                if drop > meet:
                    new[h-1, c] += w*(drop-meet)
                if meet:
                    new[h-1, c+1] += w*meet
            states = new
    # Translate the polynomial in (x-1) back to counts of exactly j old ends.
    for t, total in totals.items():
        hist = Counter()
        for (h, k), w in total.items():
            for j in range(k+1):
                hist[h, j] += w*comb(k, j)*(-1)**(k-j)
        assert min(hist.values()) >= 0
        yield t, +hist


def splits(k):
    parts = list(map(int, k))
    out = Counter()
    for i, length in enumerate(parts):
        rest = parts[:i]+parts[i+1:]
        for j, z in enumerate(parts[i+1:]):
            others = rest.copy()
            others.remove(z)
            out[''.join(map(str, sorted(others+[length+z])))] += length*z
        for x, y in combinations(range(length), 2):
            out[''.join(map(str, sorted(rest+[y-x, length-y+x])))] += 1
    assert sum(out.values()) == 21
    return out


def proposal_clock(r):
    keys = r['types']
    trans = {k: splits(k) for k in keys}
    volume = {k: factorial(7)//prod(int(a)**b*factorial(b) for a, b in Counter(k).items()) for k in keys}
    assert sum(volume.values()) == 5040
    joint = Counter()
    for k in keys:
        for j, n in trans[k].items():
            v, rem = divmod(volume[k]*n, 21)
            assert not rem
            joint[k, j] = v
    assert joint == {(keys[i], keys[j]): w for i, j, w in r['joint']}

    def score(mass, den):
        assert sum(mass.values()) == den
        v = {k: Fraction(mass[k], volume[k]*den) for k in keys}
        return sum(n*max(v[i], v[j]) for (i, j), n in joint.items())/2
    laws = [Counter({'1111111': 1})]
    for _ in range(max(y['t'] for y in r['series'])+1):
        step = Counter()
        for k, val in laws[-1].items():
            for j, n in trans[k].items():
                step[j] += val*n
        laws.append(step)
    for obj in r['series']:
        t = obj['t']
        blurred = {k: 21*laws[t][k]+laws[t+1][k] for k in keys}
        # Sum over the binomial number of changes in t proposals.
        raw = {k: sum(comb(t, j)*7**(t-j)*2**j*laws[j][k] for j in range(t+1)) for k in keys}
        assert Fraction(obj['action']) == score(laws[t], 21**t)
        assert Fraction(obj['uncertain']) == score(blurred, 2*21**(t+1))
        assert Fraction(obj['proposal']) == score(raw, 49**t)
        assert Fraction(obj['distinct_proposal']) == Fraction(45, 49)**t


def example(r):
    from audit_first import connect
    base = [tuple((2*i, 2*i+1) for i in range(7)),
            ((0, 3), (1, 2))+tuple((2*i, 2*i+1) for i in range(2, 7))]
    for start, log in zip(base, r['records'], strict=True):
        current, events = start, 0
        old = set(range(14))
        for t, (i, j) in enumerate(r['stream'], 1):
            edge = tuple(sorted((2*i, 2*j+1)))
            hit = edge in current
            if not hit:
                current = connect(current, edge)
                events += 1
                old.difference_update(edge)
            _, _, changed, count, p, sign, rank, untouched = log[t-1]
            assert changed == int(not hit) and count == events
            assert set(current) == {tuple(sorted((2*h, 2*x+1))) for h, x in enumerate(p)}
            assert sorted(old) == untouched
            if events == 8:
                assert rank == 2 and not old
    assert r['eighth'][0][0] == 9 and r['eighth'][1][0] == 8


def verify(data):
    proposal_clock(data['clocks'])
    rows = data['replay']['rows']
    for (t, z), row in zip(marked(7, [r['t'] for r in rows]), rows, strict=True):
        assert t == row['t'] and z == {(h, m): w for h, m, w in row['hist']}
    for small in data['small']:
        n = small['n']
        for t, freq in marked(n, range(len(small['total']))):
            assert freq == {(h, m): v//factorial(n) for h, m, v in small['hist'][t]}
    example(data['example'])
