"""Compare unknown transit aliases and actual diverters as one job grows."""
import json
import ring
import receipt


def physical(target,source,cut):
    # Group the destinations by complete periodic tail. The finite prefix
    # determines whether a plate with the same tail can still open.
    by_tail = {}
    for i,w in enumerate(target):
        by_tail.setdefault(w>>cut,[]).append(i)
    masks = [[0]*len(source) for h in ring.WALL]
    for j,x in enumerate(source):
        for i in by_tail.get(x>>cut,[]):
            lost = (target[i]^x).bit_count()
            for h,v in zip(ring.WALL,masks):
                if lost<h:
                    v[j] |= 1<<i
    return [receipt.actual(v) for v in masks]


def trial(n,p,d,match):
    m = ring.traffic(n,p,0,d)
    if m is None:
        return None
    size = m.start+2*p+m.period
    a,b,c = [[receipt.delayed(m,p,i,k,size) for i in range(n)] for k in (0,1,2)]
    sources = {}
    for group in (a,b,c):
        for i,x in enumerate(group):
            sources[x] = sources.get(x,0) | (1<<i)
    explanations,forced = match(sources[word] for word in b)
    lost = sum(1<<i for i in range(n) if b[i]!=a[(i+1)%n])
    aligned = physical(a,a,size-m.period)
    if any(row!=(n,0,0,0,1) for row in aligned):
        raise ValueError('equal transit control')
    return (m.start,m.period,m.queue,lost,explanations,forced,
            tuple(physical(a,b,size-m.period)))


def survey():
    for n in range(3,37):
        match = receipt.matcher(n)
        for p in range(3,9):
            catalog,records = [],[]
            for d in range(1,(n-1)*(p-2)+2):
                r = trial(n,p,d,match)
                if r is None:
                    records.append(None)
                    continue
                if r[-1] not in catalog:
                    catalog.append(r[-1])
                records.append(r[:-1]+(catalog.index(r[-1]),))
            yield dict(n=n,p=p,catalog=catalog,records=records)


if __name__=='__main__':
    for row in survey():
        print(json.dumps(row,separators=(',',':')),flush=True)
