"""Read-only replay, independent block permutation and direct set scoring."""
import json
from collections import Counter
from itertools import combinations
from pathlib import Path
from gas import trial, encode
from score import points, score

def blocks(phase):
    for y in range(phase,16,2):
        for x in range(phase,16,2):
            q = [16*((y+i)%16)+(x+j)%16 for i in range(2) for j in range(2)]
            yield sum(1<<i for i in q),dict(zip(q,q[::-1]))

tiles = [list(blocks(p)) for p in range(2)]

def tick(x,t,labels=None):
    result = x
    for mask,opp in tiles[t%2]:
        b = x&mask
        if b.bit_count()==1:
            i = b.bit_length()-1
            j = opp[i]
            result ^= b | (1<<j)
            if labels is not None:
                labels[j] = labels.pop(i)
    return result

def dist(i,j):
    return max(min((a-b)%16,(b-a)%16) for a,b in zip(divmod(i,16),divmod(j,16)))

def check(r,c):
    h = [int(z,16) for z in r['history']]
    base = points(r['history'][8])
    labels = {i:i for i in base}
    sources = []
    for t in range(14):
        assert tick(h[t],t,labels if t>=8 else None)==h[t+1]
        if t in (9,11,13):
            sources.append(labels.copy())
    groups = [{j:set() for j in s} for s in sources]
    for a,row in zip(base,r['singles']):
        x = h[8]^(1<<a)
        for t in range(6):
            x = tick(x,t)
            if t%2:
                assert x==int(row[t//2],16)
                for j,g in groups[t//2].items():
                    if not x>>j&1:
                        g.add(a)
    d = groups[-1]
    far = {tuple(sorted(p)) for p in combinations(d,2) if dist(*p)>=5}
    shared = [(d[i],d[j],i,j) for i,j in far if d[i]&d[j] and d[i]-d[j] and d[j]-d[i]]
    assert len(shared)==c['partial'] and len(far)==c['far']
    paths = Counter()
    for i,j in far:
        seq = ''
        for s,g in zip(sources,groups):
            by_origin = {v:g[k] for k,v in s.items()}
            a,b = by_origin[labels[i]],by_origin[labels[j]]
            seq += 'E' if not a or not b else 'I' if a.intersection(b) else 'D'
        paths[seq] += 1
    assert paths==c['paths']
    near = {j:min(base,key=lambda i:dist(i,j)) for j in d}
    popular = {i for i in base if sum(i in s for s in d.values())*2>=len(d)}
    rates = [[0,0],[0,0]]
    totals = [[[0]*4 for _ in range(5)] for _ in range(2)]
    def remote(s):
        return {tuple(sorted(p)) for p in combinations(s,2)} & far
    for (u,v),z in zip(combinations(base,2),r['doubles']):
        x = h[8]^(1<<u)^(1<<v)
        for t in range(6):
            x = tick(x,t)
        assert x==int(z,16)
        lost = {j for j in d if not x>>j&1}
        for a,b,i,j in shared:
            if (u in a and u in b and v not in a and v not in b) or (
                    v in a and v in b and u not in a and u not in b):
                k = 0
            elif u in a and u not in b and v in b and v not in a or (
                    v in a and v not in b and u in b and u not in a):
                k = 1
            else:
                continue
            rates[k][0] += i in lost and j in lost
            rates[k][1] += 1
        cut = {u,v}
        preds = [{j for j in d if d[j]&cut},{j for j in d if labels[j] in cut},
                 set(),{j for j in d if near[j] in cut},set(d) if popular&cut else set()]
        for rows,y,ps,n in [(totals[0],lost,preds,len(d)),
                            (totals[1],remote(lost),map(remote,preds),len(far))]:
            for row,p in zip(rows,ps):
                for k,count in enumerate((len(y&p),len(p-y),len(y-p),n-len(y|p))):
                    row[k] += count
    assert rates==c['rates'] and totals==[c['single'],c['joint']]

def main():
    if not __debug__:
        raise RuntimeError('Enable assertions')
    root = Path(__file__).resolve().parent
    data = [(root/name).read_bytes().splitlines(keepends=True) for name in ('states.jsonl','counts.jsonl')]
    rows = []
    for seed,line,count in zip(range(19001,19049),*data,strict=True):
        r = trial(seed)
        assert encode(r).encode()==line
        c = score(r)
        assert encode(c).encode()==count
        check(r,c)
        rows.append(c)
    print('PASS',len(rows),'starts')
    for key in ('size','far','partial'):
        print(key,sum(c[key] for c in rows),sum(bool(c[key]) for c in rows))
    print('doubles',sum(c['size']*(c['size']-1)//2 for c in rows))
    print(Counter(i for c in rows for i in c['sizes']))
    print(sum((Counter(c['paths']) for c in rows),Counter()))
    for k in range(2):
        z = [c['rates'][k] for c in rows]
        print('rate',k,sum(a for a,b in z),sum(b for a,b in z),sum(b>0 for a,b in z),sum(2*a>b for a,b in z))
    for key in ('single','joint'):
        for group in zip(*(c[key] for c in rows)):
            a,b,c,d = map(sum,zip(*group))
            print(key,a,b,c,d,sum((a,b,c,d)),round(2*a/(2*a+b+c or 1),6))

if __name__=='__main__':
    main()
