"""Finite state machine for the inherited six-channel installation, in thirds."""
from collections import namedtuple
from csv import DictReader
from fractions import Fraction
from functools import cache
from pathlib import Path

BASE = Path(__file__).resolve().parent
EDGES = 'abcdxe'
BETA = dict(L=(0,2), R=(1,3), P=(0,4,3), Q=(1,4,2), I=(5,))
PORT = dict(X=(4,), U=(0,1), D=(2,3), V=(0,5,3), W=(2,5,1))
Trace = namedtuple('Trace','states moves mu')
Origin = namedtuple('Origin','trial row bed pre normal start W U')


def read(name):
    with (BASE/name).open() as f:
        yield from DictReader(f,delimiter='\t')


def tsv(header,rows):
    labels = header.split()
    lines = ['\t'.join(labels)]
    for row in rows:
        assert len(row)==len(labels)
        lines.append('\t'.join(map(str,row)))
    return '\n'.join(lines)+'\n'


def pack(h):
    assert all(0<=z<=15 for z in h)
    return ''.join('0123456789ABCDEF'[v] for v in h)


def unpack(s):
    return tuple(int(k,16) for k in s)


@cache
def service(h):
    return ''.join(m for m,p in PORT.items() if all(h[i] for i in p)) or '-'


def live(h):
    return service(h)!='-'


def at(tr,n):
    return tr.states[n if n<tr.mu else tr.mu+(n-tr.mu)%(len(tr.states)-tr.mu)]


def cycle(tr):
    return tr.states[tr.mu:]


def encode(tr):
    return tr.moves[:tr.mu]+'|'+tr.moves[tr.mu:]


class Bed:
    def __init__(self,order,slow,j,l,t,H=4,q=4,wear=1):
        assert sorted(order)==sorted(EDGES)
        self.spec = order,slow,j,l,t,H,q,wear
        self.order,self.slow = order,slow
        self.max,self.q = 3*H,3*q
        self.loss = tuple(wear if k==slow else 3 for k in EDGES)
        self.links = tuple((EDGES.index(a),EDGES.index(b)) for a,b in zip(order,order[1:]))
        u,v = 30*j+3,30*l+9
        self.r = tuple(30*H+max(0,w) for w in (-u,u,v,-v))+(0,60*H+30*t+15)
        self.base = {m:sum(self.r[i] for i in p) for m,p in BETA.items()}
        assert len({v%10 for v in self.base.values()})==5

    def price(self,h,paths=BETA):
        return {m:sum(self.r[i]+10*h[i] for i in p)
                for m,p in paths.items() if all(h[i] for i in p)}

    @cache
    def choose(self,h):
        fees = self.price(h)
        return min(fees,key=fees.get) if fees else '-'

    @cache
    def step(self,h,m,alpha=False):
        use = BETA.get(m,())
        assert (m=='-' or m in BETA) and all(h[i] for i in use)
        w = [max(0,z-self.loss[i]+self.q*((i in use)+(alpha and i==4)))
             for i,z in enumerate(h)]
        extra = [3*(max(0,z-self.max)//6) for z in w]
        out = [min(self.max,z) for z in w]
        for i,j in self.links:
            out[j] += extra[i]
            out[i] += extra[j]
        return tuple(min(z,self.max) for z in out)

    def day(self,h,miss=False):
        return self.step(h,'-' if miss else self.choose(h))

    def roll(self,h,alpha=False):
        seen,word = {},[]
        while h not in seen:
            seen[h] = len(seen)
            m = self.choose(h)
            if alpha:
                costs = self.price(h,PORT)
                assert min(costs,key=costs.get)=='X' and m in 'LRI'
            word.append(m)
            h = self.step(h,m,alpha)
        return Trace(tuple(seen),''.join(word),seen[h])

    def promise(self,tr):
        loop = cycle(tr)
        assert all(h[4] for h in tr.states)
        assert set(tr.moves[tr.mu:]) & set('PQ') and set(tr.moves[tr.mu:]) & set('LRI')
        return any({self.choose(h[:4]+(s[4],h[5])) in 'PQ' for s in loop}=={True,False}
                   for h in loop)

    def margin(self,h):
        nights = [(z+d-1)//d for z,d in zip(h,self.loss)]
        return max(min(nights[i] for i in p) for p in PORT.values())


def origins():
    for e in read('seed.tsv'):
        b = Bed(e['order'],e['slow'],*(int(e[z]) for z in 'j l t H q wear'.split()))
        pre = b.roll((b.max,)*6,True)
        normal = b.roll(cycle(pre)[int(e['cut'])])
        assert b.promise(normal)
        start = cycle(normal)[int(e['phase'])]
        W,U = b.roll(b.day(start,True)),b.roll(b.day(start))
        assert (encode(pre),encode(normal),pack(start),pack(W.states[0]),encode(W))==tuple(
            e[k] for k in ['pre','normal','before','wet','actual'])
        assert len(cycle(W))==22 and len(cycle(U))==4 and W.mu==3 and U.mu==0
        assert all(not h[4] for h in W.states)
        assert tuple(live(h) for h in W.states)==(False,False)+(True,)*23
        assert all(live(h) for h in U.states)
        yield Origin(e['trial'],e,b,pre,normal,start,W,U)


def roots(distinct=True):
    seen = set()
    for o in origins():
        token = (o.bed.spec,o.start)
        if token not in seen or not distinct:
            yield o
        seen.add(token)


# Day 1 is the first morning after the challenged delivery.
Loss = namedtuple('Loss','kind failed first stable total last rate')


def loss(tr):
    ok = [live(s) for s in tr.states]
    bad = [i for i,yes in enumerate(ok,1) if not yes]
    fail = bad[0] if bad else 0
    back = next((i for i,yes in enumerate(ok+ok[tr.mu:],1) if yes and fail and i>fail),0)
    rate = Fraction(sum(not v for v in ok[tr.mu:]),len(ok)-tr.mu)
    stable = 0 if rate else bad[-1]+1 if bad else 1
    kind = ('H' if not fail else 'D' if fail>1 else
            'S' if stable else 'F' if back else 'N')
    return Loss(kind,fail,back,stable,'inf' if rate else len(bad),
                'inf' if rate else bad[-1] if bad else 0,rate)


def compare(w,u):
    def score(x):
        return (float('inf'),)*2 if x.rate else (x.total,x.last)
    a,b = score(w),score(u)
    return ('=' if a==b else '+' if all(x<=y for x,y in zip(a,b))
            else '-' if all(y<=x for x,y in zip(a,b)) else '?')
