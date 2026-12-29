"""A fixed leveling plane, with no reference to which bead should go where."""
from functools import cache
from itertools import permutations
from typing import NamedTuple
from plate import ABC, BLANK, Key, compact, decode, decide, hit, read, rows, settings, table

POSITIONS = [(r,c,'012'.replace(str(r),'').replace(str(c),'')) for r,c in permutations(range(3),2)]
HEADER = 'p H i j B w'


def cool(x,n,B):
    if n==0:
        return x
    return max(0,min(x-1,B)-n+1)


def clean(h,n,B):
    if not n:
        return h
    return tuple(cool(z,n,B) for z in h)


class Device(NamedTuple):
    p:int
    H:int
    i:int
    j:int
    B:int
    w:int

    def start(self):
        h = BLANK
        for track,d in ((0,0),(3,self.i),(1,self.j),(4,self.i)):
            h = hit(clean(h,d,self.B),track,self.p,self.H)
        return clean(h,self.w,self.B)

    def age(self):
        return self.i+self.j

    def produce(self,h,r,c):
        first = hit(h,int(r),self.p,self.H)
        second = clean(first,self.i,self.B)
        third = hit(second,3+int(c),self.p,self.H)
        return clean(third,self.j,self.B)

    def step(self,h,r):
        answer = decide(h,r)
        if answer=='-':
            return answer,None
        return answer,self.produce(h,r,answer)

    def contacts(self):
        # Read a non-target cell in local coordinates.
        # 0 strikes its row, 1 its column, 2 neither.
        def strike(z):
            return z+self.p if z+self.p<=self.H else 0
        return tuple((cool(strike(z),self.age(),self.B),
                      cool(strike(cool(z,self.i,self.B)),self.j,self.B),
                      cool(z,self.age(),self.B)) for z in range(self.H+1))


def witness(seq,d):
    longest = run = 0
    prev = ''
    for ch in seq:
        run = 1+int(ch==prev)*run
        longest = max(run,longest)
        prev = ch
    assert longest==d


def projected(trans,z,d):
    start = (z,'-',0)
    paths = {start:''}
    pending = [start]
    first = None
    for item in pending:
        x,last,n = item
        path = paths[item]
        if x==0:
            if first is None:
                first = path
            if last!='0' or n<d:
                return first,path+'0',len(paths)
        for c in ABC:
            streak = n+1 if c==last else 1
            if streak>d:
                continue
            q = trans[x][int(c)],c,streak
            if q not in paths:
                paths[q] = path+c
                pending.append(q)
    assert len(paths)<=len(trans)*(1+3*d)
    return first,None,len(paths)


def first(words):
    return min(words,key=lambda t:(len(t),t)) if words else None


def score(k,h,one):
    assert rows(h)==ABC and h[0]==h[4]==h[8]==0
    assert cool(k.p,k.i,k.B)+k.p>k.H
    size = 0
    miss = None
    for d in range(1,1+(k.H+k.age()-1)//k.age()):
        hidden,visible = [],[]
        for r,c,o in POSITIONS:
            fail,ask,n = one(h[3*r+c],d)
            size += n
            letters = str(r)+str(c)+o
            if fail is not None:
                hidden.append(''.join(letters[int(z)] for z in fail))
            if ask is not None:
                visible.append(''.join(letters[int(z)] for z in ask))
        if hidden and miss is None:
            miss = d-1,first(hidden)
        if visible:
            R,prefix = miss
            U,requested = d-1,first(visible)
            break
    else:
        raise AssertionError('silence bound')
    assert U>=R
    witness(prefix,R+1)
    witness(requested,U+1)
    # Materialize both shortest counterexamples with the actual outlet.
    x = h
    for r in prefix:
        assert rows(x)==ABC
        c,x = k.step(x,r)
        assert c==r
    assert rows(x)!=ABC
    y = h
    for r in requested[:-1]:
        c,y = k.step(y,r)
        assert c==r
    assert k.step(y,requested[-1])[0]=='-'
    return R,U,prefix,requested,compact(x),compact(y),size


def pieces(name,fields,rows,chunk=40000):
    for j in range(0,len(rows),chunk):
        yield name+str(1+j//chunk)+'.tsv',table(fields,rows[j:j+chunk])


def ready():
    from plate import HERE
    j = 1
    while (HERE/f'limits{j}.tsv').exists():
        yield from read(f'limits{j}')
        j += 1
    assert j>1


def key(r):
    return Device(*(int(r[n]) for n in HEADER.split()))


def tables():
    records,grid = [],[]
    total = 0
    for p,H,i,j in settings():
        a,b = [],[]
        for B in range(1,H+1):
            k = Device(p,H,i,j,B,0)
            base = k.start()
            one = None
            for w in range(7):
                total += 1
                h = clean(base,w,B)
                if rows(h)!=ABC:
                    a.append('.')
                    b.append('.')
                    continue
                if one is None:
                    trans = k.contacts()
                    one = cache(lambda z,d:projected(trans,z,d))
                t = Device(p,H,i,j,B,w)
                info = score(t,h,one)
                a.append(compact((info[0],)))
                b.append(compact((info[1],)))
                records.append((*t,compact(h),*info))
        grid.append((p,H,i,j,''.join(a),''.join(b)))
    assert total==1400000
    out = {'brush.tsv':table('p H i j board demand',grid)}
    out.update(pieces('limits',HEADER+' h R U prefix challenge off end visited',records))
    return out
