"""Read-only exhaustive replay with tuple states and Tarjan's algorithm."""
from itertools import product
from pathlib import Path
import signal

def classify(a,b,c,clock=False):
    def steps(v):
        i,j,p=v
        if p!=1:
            yield (int(a[i*2+(int(j==1) if c is None else c)]),j,1 if clock else -1),1
        if p!=0:
            yield (i,int(b[j*2+int(i==1)]),0 if clock else -1),2

    index={}
    low={}
    active=set()
    stack=[]
    result={}
    def visit(v):
        low[v]=index[v]=len(index)
        stack.append(v)
        active.add(v)
        for w,_ in steps(v):
            if w not in index:
                visit(w)
                low[v]=min(low[v],low[w])
            elif w in active:
                low[v]=min(low[v],index[w])
        if low[v]!=index[v]:
            return
        group=set()
        while True:
            w=stack.pop()
            active.remove(w)
            group.add(w)
            if w==v:
                break
        labels=possible=outputs=0
        for w in group:
            outputs|=2 if w[1]==1 else 1
            for t,k in steps(w):
                if t in group:
                    labels|=k
                else:
                    possible|=result[t]
        if labels==3:
            possible|=outputs
        for w in group:
            result[w]=possible

    pair=[]
    for i in range(2):
        bits=0
        for p in ((0,1) if clock else (-1,)):
            root=(i,0,p)
            if root not in index:
                visit(root)
            bits|=result[root]
        pair.append(bits)
    return {(1,2):1,(2,1):2}.get(tuple(pair),0)

def tables(n):
    return [''.join(t) for t in product('012'[:n],repeat=n*2)]

def check(n,expected):
    rows=Path(f'b{n}.txt').read_bytes().splitlines(keepends=True)
    assert len(rows)==729
    totals=[0]*6
    bs=tables(n)
    for a,row in zip(tables(3),rows):
        assert len(row)==2*len(bs)+1 and row.endswith(b'\n')
        for j,b in enumerate(bs):
            x=classify(a,b,None,True)
            y=classify(a,b,None)
            z=classify(a,b,0)
            w=classify(a,b,1)
            assert row[j*2:j*2+2]==('%02x'%(((w*4+z)*4+y)*4+x)).encode(),(a,b)
            for k,test in enumerate((x,y,y and not z,y and not z and not w,
                                     z and w and not y,y and z and w)):
                totals[k]+=bool(test)
    print(n,len(rows)*len(bs),totals,flush=True)
    assert totals==expected

if __name__=='__main__':
    if not __debug__:
        raise RuntimeError('Assertions required')
    signal.alarm(900)
    check(2,[537,384,0,0,2,98])
    check(3,[15414,10145,7,1,195,3098])
