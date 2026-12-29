"""Take away one contact, for every order, from the very start of the history."""
from collections import Counter
from functools import cache
from itertools import permutations
from ring import (B, EDGE, PARAM, FIELDS, SUMMARY, track, costs, takeover, miss,
                  service, record, text, tsv)

CHAINS = [p for p in permutations(range(6)) if p[0]<p[-1]]
assert len(CHAINS)==360
NAMES = FIELDS.replace('ring','chain')
BILLS = tuple((j,l,t,costs(j,l,t)) for j,l,t in PARAM)
assert all(len({a%10 for a in r})==5 for j,l,t,r in BILLS)


def drains(H,q,order):
    contacts = [[] for i in range(6)]
    for a,b in zip(order,order[1:]):
        contacts[a].append(b)
        contacts[b].append(a)

    @cache
    def advance(h,k,active=False,spill=True):
        wet = B[k] if k>=0 else ()
        s = [max(0,n-1+q*((i in wet)+(active and i==4))) for i,n in enumerate(h)]
        out = [min(H,n) for n in s]
        if spill:
            for i,n in enumerate(s):
                share = (n-H)//2
                if share>0:
                    for j in contacts[i]:
                        out[j] = min(H,out[j]+share)
        return tuple(out)
    return advance


def scan(H,q,index,grid=BILLS):
    advance = drains(H,q,CHAINS[index])
    count = Counter(bases=len(grid))
    cases = []
    for j,l,t,r in grid:
        pre = track((H,)*6,r,advance,active=True)
        if pre is None:
            continue
        count['admit'] += 1
        for cut,h in enumerate(pre.states[pre.mu:]):
            count['cuts'] += 1
            normal = track(h,r,advance)
            if not takeover(normal,r):
                continue
            count['takes'] += 1
            old = set(pre.moves+normal.moves)
            for phase,z in enumerate(normal.states[normal.mu:]):
                count['missed'] += 1
                failed = miss(z)
                post = track(failed,r,advance)
                if service(failed):
                    count['held' if all(service(s) for s in post.states) else 'delayed'] += 1
                else:
                    detail = record(failed,old,normal,post,r,advance,count)
                    cases.append((H,q,index,j,l,t,cut,phase,text(z),*detail))
    assert count['missed']==count['held']+count['delayed']+count['loss']
    assert count['loss']==count['gone']+count['flicker']+count['hard']
    advance.cache_clear()
    return tuple(count[key] for key in SUMMARY.split()),cases


def tables(progress=None):
    output,counts = {},[]
    for H in range(2,9):
        part = []
        for q in range(3,7):
            for i,order in enumerate(CHAINS):
                n,rows = scan(H,q,i)
                counts.append((H,q,i,''.join(EDGE[v] for v in order),*n))
                part.extend(rows)
        for start in range(0,len(part),12000):
            output[f'line{H}_{start//12000}.tsv'] = tsv(NAMES,part[start:start+12000])
        if progress:
            progress(H,len(part))
    output['chains.tsv'] = tsv('H q chain order '+SUMMARY,counts)
    return output
