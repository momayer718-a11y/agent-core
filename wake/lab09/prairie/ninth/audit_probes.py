"""Cross-check strategies and lower bounds by intervals of possible vote totals."""
from functools import lru_cache
from itertools import product
import json

from audit import read
from decisions import Search


def move(interval,add,mod,y):
    lo,hi = interval
    shift = add-y*mod
    lo,hi = max(0,lo+shift),min(mod,hi+shift)
    return (lo,hi) if lo<hi else (0,0)


def split(n,box,j):
    a,b,c = box
    mid = (n+1)//2
    for y in (0,1):
        line = move(a,j,n+1,y)
        if j==mid:
            z = move(c,j,n,y),move(b,j-1,n,y)
        else:
            z = tuple(move(x,j-int(j>mid),n,y) for x in (b,c))
        if line[1] and any(x[1] for x in z):
            yield y,(line,*z)


def initial(n):
    return ((0,n+1),(0,n),(0,n))


def disprove(n,feedback,d):
    # Branch separately on answers only if future probes may depend on them.
    @lru_cache(None)
    def possible(boxes,left):
        if not boxes:
            return True
        if not left:
            return False
        if not feedback and left<=4:
            if any(not flexible(box,left) for box in boxes):
                return False
        for j in range(1,n+1):
            children = {v for b in boxes for _,v in split(n,b,j)}
            if feedback:
                ok = all(possible((v,),left-1) for v in children)
            else:
                ok = possible(tuple(sorted(children)),left-1)
            if ok:
                return True
        return False

    @lru_cache(None)
    def flexible(box,left):
        return left>0 and any(all(flexible(v,left-1) for _,v in split(n,box,j)) for j in range(1,n+1))

    assert not possible((initial(n),),d)
    assert possible.cache_info().currsize+flexible.cache_info().currsize<=300000
    possible.cache_clear()
    flexible.cache_clear()


def replay(n,feedback,witness):
    stack = [(initial(n),witness,0)]
    depth = 0
    while stack:
        box,word,k = stack.pop()
        assert word and 1<=word[0]<=n
        depth = max(depth,k+1)
        for y,child in split(n,box,word[0]):
            stack.append((child,word[y+1] if feedback else word[1:],k+1))
    return depth


def check_steps(n):
    test = Search(n,1)
    for a,z,b,j in product(range(n+1),range(n),(0,1),range(1,n+1)):
        one = [0,0]
        one[b] = 1<<(a*n+z)
        box = ((a,a+1),*((z,z+1) if b==c else (0,0) for c in (0,1)))
        result = [[0,0],[0,0]]
        for y,(line,*short) in split(n,box,j):
            for k,(lo,hi) in enumerate(short):
                if hi:
                    result[y][k] = 1<<(line[0]*n+lo)
        assert test.branches(one,j)==tuple(map(tuple,result))


def audit_probes():
    rows = read('exact.csv')
    for n in range(3,32,2):
        check_steps(n)
    certified = 0
    for row in rows:
        n,feedback,lo,hi,count = map(int,row[:5])
        if row[5]=='exact':
            assert replay(n,feedback,json.loads(row[-1]))==lo==hi
            disprove(n,feedback,lo-1)
            certified += 1
        else:
            assert not feedback and n in (9,11) and count==300000
    print('Interval tests and minimality:',certified,'exact rows,',len(rows)-certified,'cutoffs')


if __name__=='__main__':
    audit_probes()
