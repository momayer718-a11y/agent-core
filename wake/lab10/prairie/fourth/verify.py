"""Read only. Rebuild tables and independently price all 256 possible cuts."""
import csv
import sys
from collections import Counter
from functools import cache
from itertools import combinations, product, chain, zip_longest

import first
import second

if not __debug__:
    sys.exit('Use python without -O')


def read(name, generated):
    with open(name+'.csv', newline='') as f:
        for actual, expected in zip_longest(csv.reader(f), generated):
            assert actual is not None and expected is not None
            assert actual == list(map(str, expected))
            yield expected


# Work with actual four-bit words of even parity, sorted by low digit.
# Keep ALL distinct depth profiles including dominated ones.
words = tuple(next(n for n in (j, j+8) if n.bit_count()%2 == 0) for j in range(8))
addresses = (1, 2, 4, 8)


@cache
def profiles(group, live, can_fail):
    if len({label for n, label in group}) == 1:
        return {(0,)*len(group)}
    result = set()
    for a in live:
        one = tuple(t for t in group if t[0] & a)
        nil = tuple(t for t in group if not t[0] & a)
        if not one or not nil:
            continue
        rest = tuple(b for b in live if b != a)
        lost = profiles(group, rest, False) if can_fail else [(0,)*len(group)]
        for l, r in product(profiles(nil, rest, can_fail), profiles(one, rest, can_fail)):
            it = [iter(l), iter(r)]
            normal = [next(it[bool(n & a)]) for n, label in group]
            for z in lost:
                result.add(tuple(1 + max(v,w) for v,w in zip(normal,z)))
    assert result
    return result


def price(subset):
    group = tuple((n, n in subset) for n in words)
    fees = [min(map(sum, profiles(group, tuple(b for b in addresses if b != a), False)))
            for a in addresses]
    hidden = min(map(sum, profiles(group, addresses, True)))
    fixed = min(8*m.bit_count() for m in range(8)
                if not ({n&m for n,label in group if label} &
                        {n&m for n,label in group if not label}))
    return (*fees, hidden, fixed)


prices = {frozenset(s): price(s) for k in range(9) for s in combinations(words,k)}
for k in range(9):
    print('x', k, 'hidden', Counter(v[4] for s,v in prices.items() if len(s)==k))


def totals(code):
    order = tuple(words[int(c,16)%8] for c in code)
    return tuple(map(sum, zip(*(prices[frozenset(order[:k])] for k in range(9)))))


def traces(name, generated, extra):
    header = ('code','x','y','fault','trace','result') if extra=='fault' else (
        'code','x','y','trace','mask','result')
    rows = read(name, chain([header],generated))
    next(rows)
    return rows


def check_traces(rows, code, hidden):
    # Same x and same observed history must induce the same decision.
    policy, costs, seen = {}, {}, set()
    for c, x, y, *tail in rows:
        assert c == code and 0 <= x <= 8 and 0 <= y < 8
        trace, answer = tail[int(hidden)], tail[-1]
        fault = tail[0] if hidden else -1
        assert -1 <= fault < (4 if hidden else 0)
        assert (x,y,fault) not in seen
        seen.add((x,y,fault))
        history = ()
        used = set()
        for pair in trace.split():
            a = int(pair[0])
            assert a in range(4 if hidden else 3) and a not in used
            used.add(a)
            bit = '?' if fault == a else str(int(c[y],16) >> a & 1)
            assert pair == str(a)+'='+bit
            assert policy.setdefault((x,history),a) == a
            history += (pair,)
        assert policy.setdefault((x,history),('end',answer)) == ('end',answer)
        assert answer == int(y<x)
        costs[x,y] = max(costs.get((x,y),0),len(history))
    assert len(seen) == (360 if hidden else 72)
    return sum(costs.values())


r = list(read('first',first.rows()))[1:]
assert len(set(t[0] for t in r)) == len(r) == 40320
for c,a,f,d in r:
    assert sorted(c)==list('01234567')
    v = totals(c)
    assert (a,f,d)==(v[3],v[5],3)  # isolating one word requires all three bits
aa = {c for c,a,f,d in r if a==88}
assert min(t[1] for t in r)==88 and min(t[2] for t in r)==136
assert len(aa)==1536 and aa=={c for c,a,f,d in r if f==136}
assert min(aa)=='01234567'
assert check_traces(traces('paths',first.paths(min(aa)), 'mask'),min(aa),False)==88
print('first',Counter(t[1] for t in r),Counter(t[2] for t in r))

s = list(read('second',second.rows()))[1:]
assert len(set(t[0] for t in s)) == len(s) == 80640
for c,*v in s:
    ns = [int(ch,16) for ch in c]
    assert all(len({n & ~a for n in ns})==8 for a in addresses)
    p = totals(c)
    assert v==[*p[:4],max(p[:4]),p[4]]
known = {c for c,*v in s if v[4]==108}
hidden = {c for c,*v in s if v[5]==200}
assert min(t[-2] for t in s)==108 and min(t[-1] for t in s)==200
assert not known & hidden
assert check_traces(traces('faults',second.paths(min(hidden)), 'fault'),min(hidden),True)==200
print('second',len(known),len(hidden),min(known),min(hidden))
print(Counter(t[1:5].count(88) for t in s))
print(Counter((t[-2],t[-1]) for t in s))
for c,*v in s:
    if c in known or c in hidden:
        order = tuple(words[int(ch,16)%8] for ch in c)
        by_x = [prices[frozenset(order[:k])][4] for k in range(1,8)]
        assert by_x == [26,28,31,32 if c in known else 30,31,28,26]
        if c in known:
            assert v[:4] == [108]*4
print('OK')
