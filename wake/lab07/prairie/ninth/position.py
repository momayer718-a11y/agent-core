"""Availability under arbitrary routes, fixed priorities, tissue removal and relocation."""
from csv import DictReader
from functools import cache
from itertools import permutations
from pathlib import Path
from ring import (RINGS, B, NAME, contact, weather, miss, service, previous_only,
                  dates, costs, variable, NEVER, choose, track, Trace, tsv, text, word)
from chain import CHAINS, drains

ROOT = Path(__file__).resolve().parent
ALL = tuple(range(5))
ORDERS = tuple(p+(2,3) for p in permutations((0,1,4)))
DETAIL = 'H row wet menu possible choice orders crop_first crop_stable isolated joint moves worse'
PAIR = 'H row wet twin possible first stable'


def cases(kind,root=ROOT):
    prefix = {'ring':'break','chain':'line'}[kind]
    for H in range(2,9):
        n = index = 0
        while (root/f'{prefix}{H}_{index}.tsv').is_file():
            with (root/f'{prefix}{H}_{index}.tsv').open() as f:
                for e in DictReader(f,delimiter='\t'):
                    n += 1
                    if int(e['q'])>=3:
                        spec = tuple(int(e[k]) for k in ['H','q',kind,'j','l','t'])
                        h = miss(tuple(map(int,e['before'])))
                        yield spec,n,h,e
            index += 1


def menu(h):
    return tuple(j for j,v in enumerate(variable(h)) if v<NEVER)


def retain(h,j):
    return tuple(x if i in B[j] else 0 for i,x in enumerate(h))


def relocate(h):
    live = menu(h)
    on_path = {i for j in live for i in B[j]}
    idx = [i for i in range(6) if i not in on_path]
    vals = tuple(h[i] for i in idx)
    for per in sorted(set(permutations(vals))-{vals}):
        z = list(h)
        for i,v in zip(idx,per):
            z[i] = v
        z = tuple(z)
        if not service(z) and live==menu(z):
            yield z


def fixed(h,advance,order):
    trail,moves = {},[]
    while h not in trail:
        trail[h] = len(trail)
        j = next((i for i in order if variable(h)[i]<NEVER),-1)
        moves.append(j)
        h = advance(h,j)
    first,stable = dates(Trace(list(trail),moves,trail[h]))
    return 'R' if stable else 'F' if first else 'N'


def engine(kind,H,q,no):
    step = (weather(H,q,contact(RINGS[no])) if kind=='ring' else drains(H,q,CHAINS[no]))
    @cache
    def freely(h):
        assert not service(h)
        return previous_only(h,ALL,step)
    @cache
    def orders(h):
        return ''.join(fixed(h,step,t) for t in ORDERS)
    return step,freely,orders


def diagnostics(kind,root=ROOT):
    known = {}
    for spec,n,h,e in cases(kind,root):
        known.setdefault((spec,h),n)
    key = None
    for spec,n,h,e in cases(kind,root):
        if key!=spec[:3]:
            key = spec[:3]
            step,freely,orders = engine(kind,*key)
        H,q,no,j,l,t = spec
        r = costs(j,l,t)
        first = int(e['first'])
        stable = int(e['stable'])
        possible = freely(h)
        fixed_words = orders(h)
        assert not first or 0<possible<=first
        assert possible or set(fixed_words)=={'N'}
        paths = menu(h)
        a = choose(h,r)
        if a>=0:
            crop = retain(h,a)
            assert choose(crop,r)==a
            d1,d2 = dates(track(crop,r,step))
        else:
            d1 = d2 = 0
        cold = [freely(retain(h,NAME.index(m))) for m in e['open_old'].strip('-')]
        joint = int(bool(stable and cold and not any(cold) and
                         e['old_at']=='0' and e['fresh']!='-'))
        pairs = []
        for z in relocate(h):
            assert sum(z)==sum(h) and choose(z,r)==a
            early,late = dates(track(z,r,step))
            p = freely(z)
            assert not early or 0<p<=early
            pairs.append((H,n,text(z),known.get((spec,z),0),p,early,late))
        worse = sum(p[4]==0 for p in pairs)
        yield ((H,n,text(h),word(paths) or '-',possible,word([a]),fixed_words,d1,d2,
                ','.join(map(str,cold)) or '-',joint,len(pairs),worse),pairs)


def tables(root=ROOT):
    out = {}
    for kind in ('ring','chain'):
        details,pairs = [],[]
        for entry,others in diagnostics(kind,root):
            details.append(entry)
            pairs.extend(others)
        for prefix,fields,rows in (('space',DETAIL,details),('move',PAIR,pairs)):
            for i in range(0,max(len(rows),1),20000):
                out[f'{prefix}_{kind}{i//20000}.tsv'] = tsv(fields,rows[i:i+20000])
    return out
