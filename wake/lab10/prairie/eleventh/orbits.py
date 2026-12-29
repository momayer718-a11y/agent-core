"""Two calculations of the contacts made by differently shaped cams."""
from collections import Counter
from functools import lru_cache
from math import gcd, lcm
from ledger import primitive, period, rotate, require, save


def necklaces(m):
    return tuple(w for w in primitive(m)
                 if all(w <= rotate(w, j) for j in range(1, m)))


def outside_index(y):
    m = len(y)
    rotations = [rotate(y, j) for j in range(m)]
    masks = tuple(tuple(sum(1 << j for j, u in enumerate(rotations) if u[t] == c)
                        for c in '01') for t in range(m))
    count = Counter(u[:s] for u in rotations for s in range(1, m+1))
    return y, masks, count, {r: j for j, r in enumerate(rotations)}


def collection():
    xs = [w for n in range(2, 10) for w in primitive(n)]
    ys = [outside_index(w) for m in range(1, 10) for w in necklaces(m)]
    require((len(xs), len(ys)) == (974, 127), (len(xs), len(ys)))
    return xs, ys


@lru_cache(None)
def orbit(x, q, step):
    n = len(x)
    return ''.join(x[(q+i*step) % n] for i in range(n//gcd(n, step)))


@lru_cache(None)
def frequency(x, q, step):
    return period(orbit(x, q, step))


def direct(x, index, h, fixed):
    # Bits are the actual intact ties. Compare heights and turn the wheel.
    y, masks, _, _ = index
    n, m = len(x), len(y)
    attached = (1 << m)-1
    q = 0
    seen = set()
    for t in range(100001):
        key = q, t % m, attached
        if key in seen:
            require(attached.bit_count() == 1, key)
            return -attached.bit_length(), frequency(x, q, fixed or (h+1))
        if t == 100000:
            return 0, 0
        seen.add(key)
        attached &= masks[t % m][x[q] == '1']
        step = fixed or h+attached.bit_count()
        q = (q+step) % n
        if not attached:
            return t+1, frequency(x, q, step)
    raise RuntimeError('tick ceiling')


def prefix(x, index, h, fixed):
    # Only the height history, its multiplicity in the background and
    # an orbit of constant stride are used here. No bit masks or state search.
    y, _, count, who = index
    n, m = len(x), len(y)
    text = ''
    q = 0
    for i in range(m):
        text += x[q]
        copies = count[text]
        q = (q+(fixed or h+copies)) % n
        if copies == 0:
            return i+1, frequency(x, q, fixed or h)
    step = fixed or h+1
    trace = orbit(x, q, step)
    span = lcm(len(trace), m)
    if trace*(span//len(trace)) == text*(span//m):
        return -(1+who[text]), m
    d = next(k for k in range(span) if trace[k % len(trace)] != text[k % m])
    after = (q+step*d+(fixed or h)) % n
    return m+d+1, frequency(x, after, fixed or h)


def code(word):
    return int('1'+word, 2)


DETAIL = 'x,y,live,p_live,fixed,p_fixed,one,p_one'
METRICS = ('cases,live_wrong,fixed_wrong,one_wrong,gain,loss,live_silent,'
           'silent_wrong,fixed_silent,one_silent,max_clear,cut')
SUMMARY = 'h,n,m,'+METRICS
WITNESS = 'h,x,y,phase,first_m,position_after_m,step,tail'


def sweep():
    xs, ys = collection()
    total, witnesses, tables = [], [], []
    for h in range(1, 5):
        rows = []
        counts = {}
        for x in xs:
            n = len(x)
            for index in ys:
                y = index[0]
                m = len(y)
                k = n, m
                if k not in counts:
                    counts[k] = [0]*12
                v = counts[k]
                results = []
                for stride in (0, h+1, 1):
                    a = direct(x, index, h, stride)
                    b = prefix(x, index, h, stride)
                    require(a == b or a[0] == 0, (h, x, y, stride, a, b))
                    results.extend(a)
                rows.append((code(x), code(y), *results))
                a, pa, b, pb, c, pc = results
                v[0] += 1
                if min(pa, pb, pc) == 0:
                    v[-1] += 1
                    continue
                for i, flag in enumerate((a < 0, b < 0, c < 0,
                                          a > 0 > b, b > 0 > a,
                                          pa == 1, pa == 1 and a < 0,
                                          pb == 1, pc == 1), 1):
                    v[i] += flag
                v[10] = max(v[10], a)
                if a < 0:
                    phase = -1-a
                    text = rotate(y, phase)
                    q = (h*m+sum(index[2][text[:i]] for i in range(1, m+1))) % n
                    trace = orbit(x, q, h+1)
                    require(trace == text*(len(trace)//m), (h, x, y, text, q))
                    witnesses.append((h, x, y, phase, text, q, h+1, trace))
        tables.append(('pairs'+str(h), DETAIL, rows))
        total.extend((h, n, m, *v) for (n, m), v in sorted(counts.items()))
    require(sum(row[3] for row in total) == 494792, len(total))
    return tables+[('orbits', SUMMARY, total), ('mistaken', WITNESS, witnesses)]


if __name__ == '__main__':
    tables = sweep()
    save(tables)
    print(METRICS)
    for j in range(5):
        selected = [r[3:] for r in tables[-2][2] if not j or r[0] == j]
        print(j, [sum(s) if i != 10 else max(s)
                  for i, s in enumerate(zip(*selected))])
