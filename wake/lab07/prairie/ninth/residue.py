"""One-day sensor exchange and conserved redistribution of the remaining stock."""
from csv import DictReader
from pathlib import Path
from itertools import permutations
from ring import (RINGS, B, NAME, costs, contact, weather, miss, choose, variable,
                  NEVER, track, dates, service, Trace, tsv, text, word, encode)

ROOT = Path(__file__).resolve().parent


def losses():
    for H in range(2,9):
        with (ROOT/f'break{H}_0.tsv').open() as f:
            for n,e in enumerate(DictReader(f,delimiter='\t'),1):
                spec = tuple(int(e[k]) for k in 'H q ring j l t'.split())
                state = miss(tuple(map(int,e['before'])))
                yield spec,n,state,e


def exchanges(h):
    idx = [i for i,v in enumerate(h) if v]
    assert len(idx) <= 3
    vals = tuple(h[i] for i in idx)
    for perm in sorted(set(permutations(vals))-{vals}):
        z = list(h)
        for i,v in zip(idx,perm):
            z[i] = v
        yield tuple(z)


def priority(h,advance):
    seen,actions = {},[]
    while h not in seen:
        seen[h] = len(actions)
        j = next(i for i in (0,1,4,2,3) if variable(h)[i] < NEVER)
        actions.append(j)
        h = advance(h,j)
    return Trace(list(seen),actions,seen[h])


def evaluate(h,read,r,advance):
    j = choose(read,r)
    assert j>=0 and variable(h)[j]<NEVER and not service(h)
    after = advance(h,j)
    tr = track(after,r,advance)
    first,stable = dates(tr)
    return (first+1 if first else 0,stable+1 if stable else 0)


def tables():
    sensors,stocks = [],[]
    natural = {}
    for spec,n,h,e in losses():
        natural.setdefault((spec,h),n)
    key = None
    for spec,n,h,e in losses():
        H,q,c,j,l,t = spec
        if key != spec[:3]:
            key = spec[:3]
            advance = weather(H,q,contact(RINGS[c]))
        r = costs(j,l,t)
        a = choose(h,r)
        aa = evaluate(h,h,r,advance)
        assert aa == (int(e['first']),int(e['stable']))
        weak = tuple(int(v>0) for v in h)
        thin = evaluate(weak,weak,r,advance)
        leaves = '.'
        if int(e['strong']):
            only = (0,0,0,0,0,h[5])
            i = choose(only,r)
            leaves = str(int(i == a and advance(only,i) == advance(h,a)))
        order = priority(h,advance)
        pf,ps = dates(order)
        variants = list(exchanges(h))
        stocks.append((H,n,text(h),*aa,*thin,leaves,len(variants),pf,ps,encode(order)))
        for y in variants:
            b = choose(y,r)
            ab = evaluate(h,y,r,advance)
            bb = evaluate(y,y,r,advance)
            ba = evaluate(y,h,r,advance)
            sensors.append((H,n,text(y),natural.get((spec,y),0),NAME[a],NAME[b],
                            *aa,*bb,*ab,*ba))
    return {'stocks.tsv':tsv('H row state first stable thin_first thin_stable e_only variants fixed_first fixed_stable fixed',stocks),
            'exchange.tsv':tsv('H row swap twin action other A1 A2 B1 B2 AB1 AB2 BA1 BA2',sensors)}
