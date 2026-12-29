"""Independent verification by intervals of possible present occupancies."""
import csv
from collections import Counter,deque
from pathlib import Path


def rows(name):
    with Path(__file__).with_name(name+'.csv').open(encoding='utf-8',newline='') as f:
        return list(csv.DictReader(f))


def sizes(n,s):
    return tuple(int(b)-int(a) for a,b in zip(s,[*s[1:],n],strict=True))


def step(d,bounds,i):
    out = []
    for j,(cap,(a,b)) in enumerate(zip(d,bounds,strict=True)):
        move = (i==(j+1)%len(d))-(i==j)
        lo,hi = max(0,a+move),min(cap,b+move)
        if lo>hi:
            return (),1,0
        out.append((lo,hi))
    return tuple(out),sum(a for a,b in out),sum(b for a,b in out)


def witnesses(s,d,k,l):
    start = tuple((0,c) for c in d)
    todo = deque([(start,'')])
    seen = {start}
    expected = ['-','-']
    while todo:
        node,word = todo.popleft()
        for i,label in enumerate(s):
            dest,a,b = step(d,node,i)
            u,v = a<=k<=b,a<=l<=b
            if u!=v and expected[int(v)]=='-':
                expected[int(v)] = word+label
            if u and v and dest not in seen:
                todo.append((dest,word+label))
                seen.add(dest)
    return expected


def repeat(s,d,k,l,prefix,loop):
    bounds = tuple((0,c) for c in d)
    def apply(state,word):
        for letter in word:
            state,a,b = step(d,state,s.index(letter))
            assert a<=k<l<=b
        return state
    seen = set()
    if prefix!='-':
        bounds = apply(bounds,prefix)
    while bounds not in seen:
        seen.add(bounds)
        bounds = apply(bounds,loop)


def limits(d,k):
    n = sum(d)
    return (k-sum(max(0,g+k-n) for g in d),k+sum(max(0,g-k) for g in d))


def audit():
    spectrum = {}
    hits = Counter()
    for row in rows('arcs'):
        s = row['sensors']
        n,k,l = (int(row[h]) for h in ('n','K','L'))
        d = sizes(n,s)
        r = len(d)
        a,b = limits(d,k)
        c,e = limits(d,l)
        assert (a,b,c,e)==tuple(int(row[key]) for key in ('min_K','max_K','min_L','max_L'))
        same = b>=l and c<=k
        if r==1:
            assert same
        elif r==2:
            assert same==(min(k,n-k,*d)==min(l,n-l,*d))
        else:
            assert same==(max(d)>=max(l,n-k))
        g = 'inf' if l-k<=n-r else str(1+k*(n-l))
        assert g==row['guarantee']
        hits['same' if same else 'different'] += 1
        hits['forever' if g=='inf' else 'finite'] += 1
        spectrum[n,s,k,l] = (b<l,c>k,g)
    assert len(spectrum)==29692
    count = 0
    for row in rows('words'):
        assert row['status']=='done'
        n,k,l = (int(row[h]) for h in ('n','K','L'))
        s = row['sensors']
        d = sizes(n,s)
        u,v,g = spectrum[n,s,k,l]
        assert (u,v,g)==(row['K_only']!='-',row['L_only']!='-',row['guarantee'])
        assert witnesses(s,d,k,l)==[row['K_only'],row['L_only']]
        if g=='inf':
            repeat(s,d,k,l,row['prefix'],row['loop'])
        count += 1
    assert count==2226
    print('Catalogue witnesses, loops and boundaries:',count,len(spectrum),dict(hits))


if __name__=='__main__':
    audit()
