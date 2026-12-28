"""Read-only audit. Run with python3.14 -B verify.py, assertions enabled."""
import csv
from collections import Counter
from fractions import Fraction as Q
from functools import cache
from itertools import combinations, product
from pathlib import Path
from math import ceil

import areas
import audit
import bounds
import motion
import figure
import xml.etree.ElementTree as ET
from integral import integrate, branch

BASE = Path(__file__).resolve().parent
A = (58, 76, 76, -64, -64, -82)
B = (58, 71, 72, -62, -63, -76)


def compare(name, expected, header):
    with (BASE/(name+'.csv')).open(newline='') as fp:
        source = csv.reader(fp)
        assert next(source) == header.split()
        n = 0
        for n, row in enumerate(expected, 1):
            data = next(source)
            assert list(map(str, row)) == data, (name, n, row, data)
        assert next(source, None) is None
    print(name, n, 'records checked')
    return n


@cache
def lobes(d, fs):
    # Single slider as a pair with equal effective acceleration.
    if len(fs) == 1:
        s = f = 2*fs[0]/3
        closed = areas.single(d, fs[0])
    else:
        s, f = fs
        closed = areas.pair(d, s, f)
    mode = branch(d, s, f)
    lab = integrate(d, s, f, mode)
    assert closed == lab[:len(fs)]
    z, num = bounds.scaled(d, s, f, mode)
    assert z > 0 and lab == tuple((n/z, p/z) for n, p in num)
    for sign in (-1, 1):
        paths = motion.stroke(d, fs, direction=sign)
        for (n, p), path, friction in zip(closed, paths, fs):
            assert n >= 0 and p >= 0
            delta = sign*(p-n)
            lo, hi = (-n, max(0, delta)) if sign == 1 else (min(0, delta), n)
            assert (delta, lo, hi, (n+p)*friction) == path
    return closed


def calculate(word, fs):
    points = [[Q(0)] for _ in fs]
    for v in word:
        for series, (n, p) in zip(points, lobes(Q(abs(v), 100), fs)):
            sign = 1 if v > 0 else -1
            series.append(series[-1]-sign*n)
            series.append(series[-1]+sign*p)
    return [(x[-1], min(x), max(x), f*sum(abs(b-a) for a, b in zip(x, x[1:])))
            for x, f in zip(points, fs)]


def screen():
    # Distinct integer triples after adding (0,1,2). Compare elementary
    # symmetric polynomials instead of grouping by square sums.
    groups = {}
    for i, j, l in combinations(range(58, 85), 3):
        j -= 1
        l -= 2
        groups.setdefault((i+j+l, i*j+j*l+l*i), []).append((i, j, l))
    assert (sum(map(len, groups.values())), len(groups)) == (2925, 2463)
    stats, signs, strength = Counter(), Counter(), {}
    for a, b in sorted(pair for g in groups.values() for pair in combinations(g, 2)):
        key = ['.'.join(map(str, t)) for t in (a, b)]
        word = a+tuple(-v for v in b)
        t = Q(75, 2)+Q(sum(a)+sum(b), 100)
        s, f = Q(1, 5), Q(3, 5)
        sf = calculate(word, (s, f))
        x, y = [r[0] for r in sf]
        value = strength[word] = max(abs(x), abs(y))
        stats['zero' if not value else 'small' if value < Q(1, 1000) else 'pass'] += 1
        signs[(x > 0)-(x < 0), (y > 0)-(y < 0)] += 1
        assert bool(value) == (min(a+b)*7 < 500 < max(a+b)*7)
        # Check both response curves against the two truncated moments.
        r, u = [sum((1 if d > 0 else -1)*max(0, Q(abs(d), 100)-Q(5, 7))**k
                    for d in word) for k in (1, 2)]
        assert x == -Q(10195, 45486)*r-Q(30022, 87723)*u
        assert y == -Q(12400, 22743)*r-Q(277661, 350892)*u
        for tag in ('S', 'F', 'SS', 'FF', 'SF', 'cut', 'reverse', 'copy'):
            if tag == 'cut':
                rows = calculate(word, (s,))+calculate(word, (f,))
            elif tag == 'reverse':
                rows = calculate(tuple(-v for v in word), (s, f))
                assert [z[0] for z in rows] == [-x, -y]
            elif tag == 'copy':
                rows = calculate(a+tuple(-v for v in a), (s, f))
            else:
                rows = calculate(word, tuple(s if c == 'S' else f for c in tag))
            if tag not in ('SF', 'reverse'):
                assert all(not z[0] for z in rows)
            for i, row in enumerate(rows, 1):
                yield [*key, t, tag, i, *row]
    assert stats == dict(zero=82, small=15, **{'pass': 385})
    assert signs == {(1, 1): 270, (-1, -1): 130, (0, 0): 82}
    assert len(strength) == 482 and strength[A] == Q(81822211, 6140610000)
    assert max(strength, key=strength.get) == B
    print('screen', stats, signs)


def grid(den):
    for tag in ('S', 'SS', 'F', 'FF', 'SF'):
        for offsets in product(range(-4, 5), repeat=len(tag)):
            fs = tuple(Q((1 if c == 'S' else 3)*(den+i), 5*den)
                       for c, i in zip(tag, offsets))
            if fs == tuple(sorted(fs)):
                yield tag, fs


def gate():
    for name, word in [('A', A), ('B', B)]:
        fails, late, delays = Counter(), [], Counter()
        for kind, fs in grid(80):
            rows = calculate(word, fs)
            peaks = [max(p[2]+i*p[0] for p in rows) for i in range(8)]
            hit = min((i+1 for i, x in enumerate(peaks) if x >= Q('.3')), default=0)
            if not hit:
                hit = min((1+ceil((Q('.3')-hi)/dx) for dx, _, hi, _ in rows if dx > 0),
                          default=0)
            if (max(peaks) >= Q('.3')) != (kind == 'SF'):
                fails[kind] += 1
            if kind == 'FF' and hit:
                late.append(hit)
            if kind == 'SF':
                delays[hit if 1 <= hit <= 8 else 0] += 1
            yield [name, kind, fs[0], fs[1] if len(fs)>1 else '', hit, max(peaks),
                   *rows[0], *(rows[1] if len(fs)>1 else ['']*4)]
        assert fails == ({'F': 3, 'SF': 26} if name == 'A' else {})
        assert sorted(late) == [228, 234, 240, 246, 251, 257, 263, 269]
        print(name, 'errors', fails, 'SF by cycle (0 missed)', delays)


def reorder():
    # Post-hoc observation, separate from the frozen gate scores.
    for word, milligap in [(B, -12), (B[:3]+(-63, -76, -62), 47)]:
        tops = {False: [], True: []}
        for kind, fs in grid(80):
            tops[kind == 'SF'].append(max(r[2] for r in calculate(word, fs)))
        assert round(1000*(min(tops[True])-max(tops[False]))) == milligap


def samples():
    for tag, fs in grid(40):
        rows = calculate((64, -64), fs)
        peak = max(r[2] for r in rows)
        assert all(not r[0] for r in rows)
        assert peak > Q('.209') if tag == 'SF' else peak < Q('.203')
        yield [tag, fs[0], fs[1] if len(fs)>1 else '', peak, min(r[1] for r in rows),
               0, 0 if len(fs)>1 else '', sum(r[3] for r in rows)]


def edges():
    # Include ties, simultaneous switches, and obstruction endpoints.
    for s, f in [(Q(1, 5), Q(3, 5)), (Q('.15'), Q('.75')), (Q('.75'), Q('.75')),
                 (Q('.455'), Q('.615')), (Q('.45504'), Q('.62098')),
                 (Q('.15166'), Q('.45498')), (Q('.45498'), Q('.615')),
                 (Q('.24834'), Q('.74502')), (Q('.15168'), Q('.45504'))]:
        for d in (Q(1, 4), Q('.44'), Q('.605'), Q('.75'), Q(1), 1/(s+2*f), 1/(3*s)):
            if d <= 1:
                lobes(d, (s, f))
                lobes(d, (f,))


def main():
    if not __debug__:
        raise RuntimeError('Enable Python assertions')
    assert compare('screen', screen(), 'positive negative time load item end low high heat') == 6748
    assert compare('gate', gate(), 'bill kind a b first_ever peak8 end1 low1 high1 heat1 '
                   'end2 low2 high2 heat2') == 378
    assert compare('sample', samples(), 'kind a b peak low end1 end2 heat') == 189
    assert compare('bounds', bounds.evidence(),
                   'proof case test deg_x deg_y leaves depth least_scaled') == 109
    edges()
    reorder()
    print('distinct unsigned traces', lobes.cache_info().currsize)
    tests, leaves = audit.audit()
    assert tests == 145
    print('independent interpolation', tests, 'claims', leaves, 'positive boxes')
    svg = (BASE/'paths.svg').read_text()
    assert svg == figure.render() and ET.fromstring(svg).tag.endswith('}svg')
    print('OK')


if __name__ == '__main__':
    main()
