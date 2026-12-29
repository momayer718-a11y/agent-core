"""Worst-case branching and precommitted search, using still-indistinguishable pairs."""
from probes import blocks,estimates
import csv
import json
import sys


class Limit(Exception):
    pass


REVERSE = bytes(int(format(j,'08b')[::-1],2) for j in range(256))


class Search:
    def __init__(self,n,adaptive,cap=300000):
        self.n = n
        self.adaptive = adaptive
        self.cap = cap
        self.memo = {}
        self.width = n*(n+1)
        self.big = (1<<self.width)-1
        self.size = (self.width+7)//8
        self.ops = {}
        for j in range(1,n+1):
            mid = n//2+1
            rows = []
            for b in (0,1):
                move = j-int(j>mid or (j==mid and b==0))
                line = (1<<((n+1-j)*n))-1
                short = self.big//((1<<n)-1)*((1<<(n-move))-1)
                delta = j*n+move
                rows.append((line&short,self.big^(line|short),delta,self.width+n-delta))
            if j==mid:
                rows.reverse()
            self.ops[j] = rows

    def reflected(self,v):
        return int.from_bytes(v.to_bytes(self.size,'little').translate(REVERSE),'big')>>(8*self.size-self.width)

    def branches(self,state,j):
        x,y = state
        if j==self.n//2+1:
            x,y = y,x
        (a,b,s,t),(u,v,p,q) = self.ops[j]
        left = (x&a)<<s,(y&u)<<p
        right = (x&b)>>t,(y&v)>>q
        if self.adaptive:
            return (left,right)
        return ((left[0]|right[0],left[1]|right[1]),)

    def win(self,state,d):
        if not any(state):
            return True
        if not d:
            return False
        reflected = self.reflected(state[1]),self.reflected(state[0])
        key = (min(state,reflected),d)
        if key in self.memo:
            return self.memo[key]
        if len(self.memo)>=self.cap:
            raise Limit
        self.memo[key] = False
        candidates = []
        for j in range(1,(self.n+1)//2+1 if state==reflected else self.n+1):
            children = self.branches(state,j)
            count = lambda u:u[0].bit_count()+u[1].bit_count()
            candidates.append((max(map(count,children)),j,children))
        for _,j,children in sorted(candidates):
            if all(self.win(v,d-1) for v in children):
                self.memo[key] = True
                return True
        return False

    def trace(self,state,d):
        if not any(state):
            return []
        for j in range(1,self.n+1):
            kids = self.branches(state,j)
            if all(self.memo.get((min(v,(self.reflected(v[1]),self.reflected(v[0]))),d-1))
                   for v in kids if any(v)):
                child = [self.trace(v,d-1) for v in kids]
                return [j,*child] if self.adaptive else [j]+child[0]
        raise AssertionError('missing certified strategy')

    def result(self):
        lo = estimates(self.n)[self.adaptive]
        hi = lo+4 if self.adaptive else len(blocks(self.n))
        start = self.big,self.big
        for d in range(lo,hi+1):
            try:
                if self.win(start,d):
                    tree = self.trace(start,d)
                    return [self.n,self.adaptive,d,d,len(self.memo),'exact',json.dumps(tree,separators=(',',':'))]
            except Limit:
                return [self.n,self.adaptive,d,hi,len(self.memo),'cutoff','']
        raise AssertionError('no constructive bound')


def exact():
    yield ['n','feedback','lower','upper','subproblems','status','witness']
    for feedback,max_n in ((0,11),(1,31)):
        for n in range(3,max_n+1,2):
            yield Search(n,feedback).result()


if __name__=='__main__':
    out = csv.writer(sys.stdout,lineterminator='\n')
    for row in exact():
        out.writerow(row)
        print(row[:6],file=sys.stderr,flush=True)
