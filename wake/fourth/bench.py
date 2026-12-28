"""C. Count all 16-bench layouts up to unused spacing, retaining every physical multiplicity."""
from collections import Counter
from functools import cache
from itertools import combinations, permutations
from math import comb, factorial
from pathlib import Path
import json
import sys

SIZE = 16
LENGTHS = (2, 4, 7, 11)
# Ordered as four equal pairs and two mixed lengths.
ORDERS = {
    'A': ((12,11,10,9), ((9,5),(15,4))),
    '1': ((10,11,9,12), ((6,5),(18,4))),
    '2': ((9,10,12,11), ((11,5),(13,4))),
    '3': ((12,9,11,10), ((15,5),(9,4))),
    'F': ((11,12,10,9), ((6,4),(18,5))),
}


def sites(items):
    """Sorted partitions into occupied benches of capacity one or two."""
    if not items:
        yield ()
        return
    head, tail = items[0], items[1:]
    for p in sites(tail):
        yield ((head,),)+p
    for j, b in enumerate(tail):
        for p in sites(tail[:j]+tail[j+1:]):
            yield ((head, b),)+p


def runs(available):
    """Each nontrivial component is an unoriented path, never a cycle."""
    if not available:
        yield ()
        return
    for size in range(len(available)):
        for additional in combinations(available[1:], size):
            other = tuple(i for i in available[1:] if i not in additional)
            for path in permutations((available[0],)+additional):
                if path[0] > path[-1]:
                    continue
                for p in runs(other):
                    yield (path,)+p


@cache
def layouts(n):
    if n == 0:
        return [((), 1)]
    result = []
    for paths in runs(tuple(range(n))):
        s = len(paths)
        count = SIZE*factorial(s-1)*comb(SIZE-n-1, s-1)*2**sum(len(p)>1 for p in paths)
        pos = [None]*n
        j = 0
        for p in paths:
            for a in p:
                pos[a] = j
                j += 1
            j += 1
        assert j <= SIZE
        result.append((tuple(pos), count))
    assert sum(weight for _, weight in result) == factorial(SIZE)//factorial(SIZE-n)
    return result


@cache
def direct_count(items, rest):
    if rest == 0:
        return int(items == 0)
    return sum(comb(items,k)*direct_count(items-k,rest-1) for k in range(min(items,2)+1))


def costs(p, r):
    a,b,c,d,e,f,g,h = p
    v = [3 if i < 0 or j < 0 else 0 if i == j else 1 if (i-j) % 16 in (1,15) else 3
         for i in (a,b,c,d) for j in (e,f,g,h)]
    u,w,y,z = v[0],v[5],v[10],v[15]
    m6,m9,m11,m13,m15,m18 = [min(v[i],v[j]) for i,j in ((1,4),(2,8),(6,9),(3,12),(7,13),(11,14))]
    totals = (r+12*u+11*w+10*y+9*z+5*m9+4*m15, r+10*u+11*w+9*y+12*z+5*m6+4*m18,
              r+9*u+10*w+12*y+11*z+5*m11+4*m13, r+12*u+9*w+11*y+10*z+5*m15+4*m9,
              r+11*u+12*w+10*y+9*z+4*m6+5*m18)
    right = wrong = 0
    for k in range(4):
        ds = v[4*k:4*k+4]
        low = min(ds)
        if low <= 1 and ds.count(low) == 1:
            if ds[k] == low:
                right += 1
            else:
                wrong += 1
    return totals, right, wrong, (u,w,y,z).count(0)


def independent_price(p):
    pairs = [(i,j+4,n+m) for i,n in enumerate(LENGTHS) for j,m in enumerate(LENGTHS)]
    def distance(i,j):
        if p[i] < 0 or p[j] < 0:
            return 3
        diff = abs(p[i]-p[j])
        return {0:0,1:1,15:1}.get(diff,3)
    prices = {v: min(distance(i,j) for i,j,n in pairs if n==v) for _,_,v in pairs}
    moves = sum(x >= 0 for x in p)
    return tuple(moves+sum(prices[n]*k for n,k in (*zip((4,8,14,22),heavy),*light))
                 for heavy,light in ORDERS.values())


def calculate():
    cases, total = Counter(), 0
    price = {k: [1000]*5 for k in ('open', 'unusable', 'no_true', 'under_four_together')}
    winning = {k: [0]*5 for k in price}
    examples = {k: [None]*5 for k in price}
    for r in range(9):
        subtotal = 0
        for moved in combinations(range(8), r):
            for benches in sites(moved):
                for pos, weight in layouts(len(benches)):
                    at = [-1]*8
                    for station, items in zip(pos, benches):
                        for item in items:
                            at[item] = station
                    fees, good, wrong, together = costs(at, r)
                    if total % 1231 == 0:
                        assert fees == independent_price(at)
                    total += 1
                    subtotal += weight
                    usable = good >= 2 and good > wrong
                    cases['usable' if usable else 'unusable'] += weight
                    for label, allow in (('open',True), ('unusable',not usable),
                                         ('no_true',not good), ('under_four_together',together < 4)):
                        if not allow:
                            continue
                        scores = price[label]
                        for n, cost in enumerate(fees):
                            if cost == scores[n]:
                                winning[label][n] += weight
                            if cost < scores[n]:
                                scores[n] = cost
                                winning[label][n] = weight
                                examples[label][n] = dict(position=at, h=good, w=wrong, together=together)
        cases['moved_'+str(r)] = subtotal
        assert subtotal == comb(8,r)*direct_count(r, SIZE)
    for k, witnesses in examples.items():
        for i, item in enumerate(witnesses):
            assert independent_price(item['position'])[i] == price[k][i]
    assert cases['usable']+cases['unusable'] == sum(cases['moved_'+str(i)] for i in range(9))
    return dict(order=list(ORDERS), shapes=total, counts=dict(cases), minimum=price, layouts_at_min=winning,
                witnesses=examples, all_loose=list(independent_price([-1]*8)))


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('Use normal Python')
    result = calculate()
    if sys.argv[1:] == ['--show']:
        print(json.dumps(result, indent=2))
    else:
        assert not sys.argv[1:] and result == json.loads(Path(__file__).with_suffix('.json').read_text())
        print('Verified 16-bench equivalence classes, multiplicities and optimal costs.')
