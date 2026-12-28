from itertools import product
from collections import Counter
import signal

def edges(a,b,n,c):
    return [(a[2*i+(j==1 if c is None else c)]*n+j,
             i*n+b[2*j+(i==1)]) for i in range(3) for j in range(n)]

def fair(e,n):
    r=[(1<<i)|(1<<x)|(1<<y) for i,(x,y) in enumerate(e)]
    for k,row in enumerate(r):
        bit=1<<k
        for i,s in enumerate(r):
            if s&bit:
                r[i]|=row
    masks=[0,0]
    seen=set()
    for i,s in enumerate(r):
        if s in seen or not (1<<i)&(r[0]|r[n]):
            continue
        seen.add(s)
        left=right=False
        out=0
        for j,(x,y) in enumerate(e):
            if r[j]==s:
                left |= r[x]==s
                right |= r[y]==s
                out |= 1<<(j%n==1)
        if left and right:
            for u in (0,1):
                if r[u*n]&(1<<i):
                    masks[u]|=out
    return decide(masks)

def decide(m):
    assert all(m)
    return 1 if m==[1,2] else 2 if m==[2,1] else 0

def alternating(e,n):
    m=[0,0]
    for u,p in product(range(2),repeat=2):
        v=u*n
        path=[]
        while (v,p) not in path:
            path.append((v,p))
            v,p=e[v][p],1-p
        for j,_ in path[path.index((v,p)):]:
            m[u]|=1<<(j%n==1)
    return decide(m)

def run(n):
    counts=Counter()
    first={}
    with open(f'b{n}.txt','x') as f:
        for a in product(range(3),repeat=6):
            row=[]
            for b in product(range(n),repeat=2*n):
                e=edges(a,b,n,None)
                x=alternating(e,n)
                y=fair(e,n)
                z,w=[fair(edges(a,b,n,c),n) for c in (0,1)]
                assert not y or x==y
                code=x+4*y+16*z+64*w
                row.append(f'{code:02x}')
                key=(bool(x),bool(y),bool(z),bool(w))
                counts[key]+=1
                first.setdefault(key,(a,b))
            print(''.join(row),file=f)
    for k in sorted(counts):
        print(k,counts[k],first[k])

if __name__=='__main__':
    import sys
    signal.alarm(900)
    run(int(sys.argv[1]))
