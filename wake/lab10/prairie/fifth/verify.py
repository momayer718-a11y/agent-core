"""Offline audit. Run with python3.14 -B verify.py. No writes."""
import csv
import io
from collections import Counter, deque
from itertools import combinations, product
from math import gcd
from pathlib import Path
import branch
import flow
import slip
import substitute
import wheel

if not __debug__:
    raise SystemExit('Assertions must be enabled.')


def compare(data):
    for name, records in data.items():
        buf = io.StringIO()
        csv.writer(buf, lineterminator='\n').writerows(records)
        assert Path(name).read_bytes() == buf.getvalue().encode(), name
        print(name, len(records)-1, flush=True)


def columns(n):
    # Bit j in column i is bit i of configuration j.
    return [int(('1'*(1 << i)+'0'*(1 << i))*(1 << (n-i-1)), 2) for i in range(n)]


def first_audit(data):
    rows = data['census.csv'][1:]
    cols = columns(16)
    for blind in (False, True):
        start = (1 << 65536)-1
        # Word-major bit slicing. All 65536 configurations advance together.
        failures = {}
        digits = [0]*11
        pending = deque([('', start, 0, 0, 0)])
        while pending:
            w, lamp, r1, r2, driver = pending.popleft()
            bad = lamp if w.count('1') % 4 else start ^ lamp
            errors = bad & start
            if errors:
                failures[w] = errors
                start ^= errors
            if not blind:
                # Accumulate error counts on the entire 2047-word tree.
                carry = lamp if w.count('1') % 4 else ((1 << 65536)-1) ^ lamp
                for i, num in enumerate(digits):
                    digits[i], carry = num ^ carry, num & carry
            if len(w) == 10:
                continue
            dark = r1 | r2
            for x in (0, 1):
                def read(i):
                    j = i+2*x
                    return ((cols[j] & dark & ~lamp) | (cols[j+1] & ~dark & ~lamp)
                            | (cols[j+4] & dark & lamp) | (cols[j+5] & ~dark & lamp))
                if blind:
                    stop = (driver & cols[14+x]) | (~driver & cols[12+x])
                    nxt = (driver & cols[10+x]) | (~driver & cols[8+x])
                else:
                    stop, nxt = read(8), 0
                one = (stop & r1) | (~stop & ~dark & ((1 << 65536)-1))
                two = (stop & r2) | (~stop & r1)
                pending.append((w+str(x), read(0), one, two, nxt))
        observed = Counter()
        for i, row in enumerate(rows):
            observed[row[2+blind]] |= 1 << i
        if start:
            failures['-'] = start
        assert observed == failures
        if not blind:
            packed = [n.to_bytes(8192, 'little') for n in digits]
            for i, row in enumerate(rows):
                count = sum(((v[i//8] >> (i % 8)) & 1) << j for j, v in enumerate(packed))
                assert count + row[1] == 2047
        assert start.bit_count() == (0 if blind else 19)
    assert not any(row[4] and row[2] == '-' for row in rows)
    assert all('-' not in row for row in data['controls.csv'][1:])
    for code, *_ in data['controls.csv'][1:]:
        actions = [v for v in data['flips.csv'][1:] if v[0] == code]
        assert all(any(v[i] and v[-1] != '-' for v in actions) for i in (9, 10))
        assert all(v[6] for v in actions if v[1] == '1' and v[4] == 0)
    assert all(rows[60 ^ (1 << j)][1] < 1551 for j in range(8))
    assert all(rows[60 ^ (1 << j)][1] == 1551 for j in range(8, 16))


ALL = (1 << 256)-1
C = columns(8)


def symbolic(mask, slow, fast, blind):
    # Greatest invariant by backwards deletion, 256 simultaneous tables.
    # State order = 4*(phase + m*d) + residue.
    m = len(slow)
    edges = []
    valid = []
    for d in range(1+blind):
        for r in range(m):
            light = (mask >> r) % 2
            for k in range(4):
                valid.append(ALL if not k or (k == 3) == light else 0)
                pair = []
                for x in (0, 1):
                    alts = []
                    for hold, dest in enumerate((fast[r], slow[r])):
                        i = 2*d+x if blind else 4*int(k == 0)+2*x+light
                        column = C[i+4*blind]
                        group = column if hold else ALL ^ column
                        for nd in range(1+blind):
                            team = group
                            if blind:
                                team &= C[i] if nd else ~C[i]
                            alts.append((4*(dest+m*nd)+(k+x) % 4, team))
                    pair.append(alts)
                edges.append(pair)

    def back(groups, pool):
        return sum(pool[j] & team for j, team in groups)

    while True:
        nxt = [v & back(z, valid) & back(o, valid) if v else 0
               for v, (z, o) in zip(valid, edges)]
        if nxt == valid:
            break
        valid = nxt
    # Along zeroes k remains zero. Take the union of successive preimages.
    waits = {}
    for w in range(2*m+1):
        good = ALL
        for r in range(m):
            good &= valid[4*r]
        while good:
            v = good & -good
            waits.setdefault(v.bit_length()-1, w)
            good -= v
        nxt = valid.copy()
        for r in range(0, len(valid), 4):
            nxt[r] = back(edges[r][0], valid)
        if nxt == valid:
            return waits
        valid = nxt
    raise AssertionError('warmup did not stabilize')


def audit_worlds(worlds, gears):
    shapes = worlds['shapes.csv'][1:]
    assert len(shapes) == 2778
    assert len(gears['gears.csv']) == 2305
    def canonical(m, f):
        bits = f'{f:0{m}b}'
        return int(min(bits[i:]+bits[:i] for i in range(m)), 2)

    reps = {m: {canonical(m, f) for f in range(1, (1 << m)-1)} for m in range(3, 10)}
    assert {r[:4] for r in shapes} == {(m,a,b,f) for m in reps for f in reps[m]
                                        for a,b in combinations(range(1,m),2)}
    assert {r[:2] for r in gears['gears.csv'][1:]} == set(product(reps[7], range(128)))
    actual = set()
    for m, a, b, f, g, pred, live, blind, *_ in shapes:
        assert g == gcd(m, a, b)
        for d, count in enumerate((live, blind)):
            times = symbolic(f, [(r+a) % m for r in range(m)], [(r+b) % m for r in range(m)], d)
            assert len(times) == count and not blind
            for table, w in times.items():
                actual.add((m, a, b, f, 'live', f'{table:02x}', w))
    assert actual == {r[:7] for r in worlds['hits.csv'][1:]}
    assert len(actual) == 32 and {r[-1] for r in actual} == {2}
    assert all(r[-1] != '-' for r in worlds['hits.csv'][1:])
    predicted = {r[:4] for r in shapes if r[5] and r[4] == 1}
    real = {r[:4] for r in actual}
    assert len(predicted) == 32 and len(real) == 16
    assert predicted == real | {(m,a,b,canonical(m, (1 << m)-1-f)) for m,a,b,f in real}
    hits = set()
    for f, gear, offset, live, blind, *_ in gears['gears.csv'][1:]:
        slow = [(i+3+((gear >> i) % 2)) % 7 for i in range(7)]
        for d, count in enumerate((live, blind)):
            times = symbolic(f, slow, [6,0,1,2,3,4,5], d)
            assert len(times) == count and not blind
            for table, w in times.items():
                hits.add((f, gear, table, w, offset))
    assert hits == {(19,97,t,3,0) for t in (43,107)}
    assert len(gears['cuts.csv']) == 15
    assert all(r[-1] == '-' and r[-2] != '-' for r in gears['cuts.csv'][1:])
    for table in (43,107):
        rset = set(range(7))
        for _ in range(3):
            rset = {substitute.step(substitute.REAL, r, 1, 0, 'live', 0)[0] for r in rset}
        assert rset == {4,0}
        for row in gears['contacts.csv'][1:]:
            if row[2] != f'{table:02x}':
                continue
            _, _, _, orig, w, r, k, x, f, hold, t, alt, _, suffix = row
            assert (sum(map(int, w)) % 4, (19 >> r) % 2) == (k, f)
            s, q = orig, 1
            for y in '000'+w:
                j = 4*q+2*int(y)+((19 >> s) % 2)
                s = substitute.REAL[s][1+((table >> j) % 2)]
                q = (56 >> j) % 2
            assert s == r and q == int(k == 0)
            assert (t, alt) == (substitute.REAL[r][1+hold], substitute.REAL[r][2-hold])
            if suffix != '-':
                z, c = alt, (k+x) % 4
                lamp = int(c == 0)
                for y in suffix:
                    j = 4*lamp+2*int(y)+((19 >> z) % 2)
                    z = substitute.REAL[z][1+((table >> j) % 2)]
                    lamp = (56 >> j) % 2
                    c = (c+int(y)) % 4
                assert lamp != (c == 0)


def lower_bound(row, fork):
    if fork:
        mode, a, b, x, y, actions, u, v = row
        i, j = '0'*len(x), '0'*len(y)
    else:
        mode, a, b, _, _, x, y, i, j, actions, u, v = row
    assert u != v
    table = 41 if mode == 'edit' else 43
    for pre, tail, force, output in ((a,x,i,u),(b,y,j,v)):
        assert len(tail) == len(force) == len(actions)+1 and tail[-1] == '1'
        assert force.count('1') <= (mode == 'once')
        r, q = 4, 1
        for n, letter in enumerate(pre+tail, -len(pre)):
            xbit = int(letter)
            f = int(r in {0,1,4})
            new = (1-xbit if q else xbit*f)
            if n == len(actions):
                assert not q and output == new
                break
            allowed = set()
            for color in (0,1):
                if (1-xbit if q else xbit*color) != new:
                    continue
                if fork and not q and color != f:
                    continue
                brake = (table >> (4*q+2*xbit+color)) % 2
                if n >= 0 and force[n] == '1':
                    brake = 0
                allowed.add(brake)
                if color == f:
                    chosen = brake
            if n >= 0:
                assert allowed == {int(actions[n])}
            r = ((4,4,5,6,0,2,3)[r] if chosen else (r-1) % 7)
            q = new


def final_audit(subs, more):
    assert [r[3] for r in subs['substitutes.csv'][1:]] == [0]*6+[6,0,0]
    assert subs['substitutes.csv'][7][-1] == 6
    for data, name, fork in ((subs,'pairs.csv',False),(more,'branch.csv',True)):
        successes = Counter()
        for row in data[name][1:]:
            if row[-1] != '-':
                lower_bound(row, fork)
                successes[row[0]] += 1
        assert successes == ({'live':16,'edit':21} if fork else {'live':16,'edit':16,'once':21})
    short = subs['short.csv'][1:]
    assert len(short) == 240 and len(set(r[:2] for r in short)) == 240
    assert Counter(r[4:] for r in short if r[3]) == {(3,)*4:8,(4,)*4:24,(5,)*4:48}


if __name__ == '__main__':
    base = wheel.first()
    compare(base)
    first_audit(base)
    worlds = flow.survey()
    compare(worlds)
    gears = slip.slip()
    compare(gears)
    audit_worlds(worlds, gears)
    subs = substitute.substitutes(base)
    more = branch.branch()
    compare(subs)
    compare(more)
    final_audit(subs, more)
    print('OK: 131072 baseline, 1422336 constant, 1179648 geared, 52878 substitutes')
