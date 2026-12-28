"""All continuations of a rising block, and a causal substitution in ordinary traffic."""
import json
import sys
from collections import Counter
from functools import lru_cache
from itertools import product
from random import Random
from contact import ROOT, demand, emit, move, rotate, table


def runs(n, rises):
    """Maximal proper intervals, in numeric order of the start column."""
    heads = rises & ~rotate(rises,n,1)
    while heads:
        bit = heads & -heads
        heads ^= bit
        j = bit.bit_length()-1
        width = 1
        while rises & (1 << ((j+width)%n)):
            width += 1
        yield j, width


def portion(n, j, w):
    return rotate((1<<w)-1, n, j)


def small(n):
    row = (1<<n)-1

    @lru_cache(None)
    def follows(lamps, last, lock):
        need = demand(n,lamps)
        fixed = need & last if lock else 0
        free = need ^ fixed
        options = []
        selected = free
        while True:
            flip = fixed | selected
            options.append((lamps^flip,flip))
            if selected == 0:
                return options
            selected = (selected-1)&free

    @lru_cache(None)
    def guarantee(lamps,last,j,k,lock):
        region = portion(n,j,k)
        todo = [(lamps,last,1)]
        visited = set(todo)
        # Saturate the counter once all future flips in the region are forbidden.
        while todo:
            v,prev,offset = todo.pop()
            target = region ^ portion(n,j,offset)
            for z,flip in follows(v,prev,lock):
                if flip & region != target:
                    return False
                state = z,flip,min(k,offset+1)
                if state not in visited:
                    visited.add(state)
                    todo.append(state)
        return True

    for old,occ in product(range(1<<n), repeat=2):
        flip = demand(n,old) & ~occ
        new = old ^ flip
        spans = list(runs(n,new & flip))
        counts = [sum(not guarantee(new,flip,j,k,lock) for j,k in spans) for lock in (True,False)]
        yield n,old,occ,len(spans),*counts


def advance(n, state, sub=None):
    east, south, lamps = state
    flips = demand(n, lamps) & ~(east|south)
    gate = flips if sub is None else (flips & ~sub[0]) | sub[1]
    east, south, _ = move(n,east,south,gate)
    return (east,south,lamps ^ flips), flips


def prepare(n,density,seed):
    k = round(n*n*(density/100)/2)
    s = Random(seed).sample(range(n*n), 2*k)
    lamps = Random(seed + 500000)
    return (sum(1<<i for i in s[:k]), sum(1<<i for i in s[k:]),
            sum(lamps.randrange(2)<<i for i in range(n)))


def observe(n, density, seed):
    live = prepare(n,density,seed)
    hit = None
    bad = forward_change = reverse_change = 0
    for t in range(1,4*n+1):
        live,flips = advance(n,live)
        if hit is None:
            if 2 <= t <= 2*n:
                hit = next(((t,j,k) for j,k in runs(n,flips & live[2]) if k >= 3),None)
                if hit:
                    step, start, length = hit
                    region = portion(n,start,length)
                    forward = reverse = live
            continue
        gap = t-step
        prefix = min(gap,length)
        expected = region ^ portion(n,start,prefix)
        backward = portion(n,start,length-prefix)
        assert backward.bit_count() == expected.bit_count()
        forward,_ = advance(n,forward,(region,expected))
        reverse,_ = advance(n,reverse,(region,backward))
        if not bad and flips & region != expected:
            bad = t
        if not forward_change and live[:2] != forward[:2]:
            forward_change = t
        if not reverse_change and live[:2] != reverse[:2]:
            reverse_change = t
    if not hit:
        return (seed,n,density,'','','','','','','')
    return (seed,n,density,*hit,bad,forward_change,reverse_change,int(live[:2]!=reverse[:2]))


def natural():
    for ix in range(16384):
        n = (17,23,29,35)[ix//4096]
        density = (30,36,42,48)[ix//1024%4]
        yield observe(n,density,91000+ix)


if __name__ == '__main__':
    parts = [r for n in range(3,7) for r in small(n)]
    emit('witness.csv',table('n old occupied spans bad_locked bad_free',parts))
    for n in range(3,7):
        print(n, tuple(sum(r[i] for r in parts if r[0]==n) for i in (3,4,5)), flush=True)
    rows = list(natural())
    content = (json.dumps(
        dict(columns='seed n density step start width bad forward_diff reverse_diff last_diff'.split(),
             records=rows), separators=(',',':'))+'\n').encode()
    dest = ROOT/'witness.json'
    if sys.argv[1:] == ['--write']:
        with dest.open('xb') as out:
            out.write(content)
    if dest.read_bytes() != content:
        raise ValueError('witness.json mismatch')
    print('witness.json',len(rows),'records')
    chosen = [r for r in rows if r[3]!='']
    for n in (17,23,29,35,None):
        group = [r for r in chosen if n is None or n==r[1]]
        print(n,len(group),*[sum(int(bool(r[i])) for r in group) for i in (6,7,8,9)])
    print(Counter(r[5] for r in chosen),Counter(r[3] for r in chosen).most_common(6))
