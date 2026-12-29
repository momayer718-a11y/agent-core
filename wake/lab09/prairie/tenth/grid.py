"""Two independent banks. Every node routes the bead and then toggles."""
from dataclasses import dataclass
from math import isqrt
import csv
import sys


def ceil(a,b):
    return (a+b-1)//b


class Tree:
    def __init__(self,schedule):
        self.size = size = len(schedule)
        assert size>=2 and size&(size-1)==0
        self.flags = bytearray(size)
        self.leaves = [0]*size
        for i,item in enumerate(schedule):
            z = 1
            while z<size:
                z = 2*z+(i&1)
                i >>= 1
            self.leaves[z-size] = item

    def send(self):
        i = 1
        while i<self.size:
            side = self.flags[i]
            self.flags[i] ^= 1
            i = 2*i+side
        return self.leaves[i-self.size]

    def cycle(self):
        before = bytes(self.flags)
        seq = [self.send() for _ in range(self.size)]
        assert before==self.flags
        return seq


@dataclass(frozen=True)
class Design:
    r: int
    M: int

    @property
    def D(self):
        return 4*self.r

    @property
    def h(self):
        return ceil(self.M,self.r**2)

    @property
    def L(self):
        return isqrt((self.h-1)//self.D)+1

    @property
    def delta(self):
        return ceil(self.h,self.L)

    @property
    def bound(self):
        return (20*self.L+2)*self.D

    def route(self):
        t,D,h = self.M//2,self.D,self.h
        p = self.r*h
        q = p+h
        base,extra = divmod(self.delta,D)
        add = [p]*D+[t+1]*D
        remove = [q]*D+[t+1-h-base-int(j<extra) for j in range(D)]
        return add,[self.M-v for v in remove]

    def hardware(self):
        schedules = self.route()
        physical = tuple(Tree(s).cycle() for s in schedules)
        assert physical==schedules
        return physical

    def certificate(self):
        M,r,D,h,L,w = self.M,self.r,self.D,self.h,self.L,self.delta
        assert r>=4 and r&(r-1)==0 and M%2==0 and M>=4*r**3
        assert (L-1)**2*D<h<=L**2*D and h<=L*w<h+L
        assert w<=L*D and 5*L*w+2*M<4*M
        assert r**2+11<=2*r**2 and 3*r<D
        # When k is early vs late the necessary offset intervals are disjoint.
        assert (L-1)*D+w<=4*L*D-w+1
        add,ports = self.hardware()
        remove = [M-j for j in ports]
        assert all(0<j<M//2 for j in add[:D])
        assert all(M//2<j<M for j in add[D:]+ports)
        assert min(add[D:]+remove[D:])*4>=M
        assert sum(add)-sum(remove)==w
        assert sum(remove)>=4*M and sum(add)>=4*M
        assert add[0]==r*h and remove[0]==(r+1)*h
        gaps = sorted((k*w)%h for k in range(L))
        assert max(b-a for a,b in zip(gaps,gaps[1:]+[h]))<=w
        return [r,M-1,4*D-2,h,L,w,self.bound,9*self.bound*(self.bound+1)<4*(M-1)]


def offsets(n,seq,length):
    M = n+1
    data = []
    for short in (0,1):
        pair = []
        for side,period in enumerate(seq):
            pos = [0]
            for i in range(length):
                j = period[i%len(period)]
                j -= short and j>M//2
                pos.append(pos[-1]+(M-short-j if side else j))
            pair.append(pos)
        data.append(pair)
    return data


def common(n,seq,bound,limit=2000000):
    # Intervals [a,b) and [c,d) of INITIAL vote counts. Traverse only common prefixes.
    (p,q),(v,w) = offsets(n,seq,bound)
    m = n//2
    stack = [(0,0,0,n+1,0,n)]
    visited = longest = 0
    witness = (0,0)
    while stack:
        x,y,a,b,c,d = stack.pop()
        t = x+y
        if t>longest:
            longest,witness = t,(a,c)
        if t==bound or visited>=limit:
            return ['cutoff',visited,longest,*witness]
        visited += 1
        ta = n+1-m+q[y]-p[x]
        tb = n-m+w[y]-v[x]
        if a<ta and c<tb:
            stack.append((x+1,y,a,min(b,ta),c,min(d,tb)))
        if b>ta and d>tb:
            stack.append((x,y+1,max(a,ta),b,max(c,tb),d))
    return ['exact',visited,longest,*witness]


def designs():
    for r in (4,8,16,32,128,512,2048,8192):
        for M in (4*r**3,6*r**3+2,16*r**3):
            yield Design(r,M)


def tables():
    cert = [['r','n','switches','h','L','delta','upper','beats_proved_zero_lower']]
    small = [['r','n','vote_pairs','upper','status','prefixes','common_length','line','short']]
    for g in designs():
        cert.append(g.certificate())
        if g.r<=16:
            result = common(g.M-1,g.hardware(),g.bound)
            small.append([g.r,g.M-1,g.M*(g.M-1),g.bound,*result])
    return cert,small


if __name__=='__main__':
    csv.writer(sys.stdout,lineterminator='\n').writerows(tables()[int(sys.argv[1])])
