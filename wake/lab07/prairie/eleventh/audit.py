"""Independent mechanics for checking the two finite models. No simulator imports."""
import csv
from collections import namedtuple
from fractions import Fraction as Q
from functools import cache
from itertools import product
from pathlib import Path

ROOT = Path(__file__).resolve().parent
TUBES = {5:'abcde',6:'abcdxe'}
ENDPOINTS = dict(a='LS',b='RS',c='LT',d='RT',x='LR',e='ST')
SOURCES = tuple(product('LR',(4,6,8)))
UNITS = '0123456789ABCDEFGHI'
NULL = {n:(0,)*n for n in (5,6)}
WATER = {}
BATH = {}
WALK = namedtuple('Path','all word at cyc tail')
MEASURE = namedtuple('Measure','ok when steady wet times gap bad size count')
VALUES = sorted({Q(i,j) for j in range(1,9) for i in range(j+1)})


def data(name):
    with (ROOT/(name+'.tsv')).open() as handle:
        yield from csv.DictReader(handle,delimiter='\t')


def index(name,cols):
    cols = cols.split()
    ans = {}
    for r in data(name):
        k = tuple(r[c] for c in cols)
        assert k not in ans
        ans[k] = r
    return ans


def same(r,keys,*values):
    for k,value in zip(keys.split(),values,strict=True):
        assert r[k]==str(value), (r,k,value)


def compact(h):
    return ''.join(UNITS[i] for i in h)


def expand(s):
    return tuple(UNITS.index(ch) for ch in s)


def wet(h):
    return tuple(map(bool,h))


def hookup(mask,source):
    n = len(mask)
    sink = 'LR'.replace(source,'')
    pipes = [ENDPOINTS[k] for k,on in zip(TUBES[n],mask) if on]
    near = {a:[] for a in 'LRST'}
    for a,b in pipes:
        near[a].append(b)
        near[b].append(a)
    touched = [source]
    for a in touched:
        touched.extend(b for b in near[a] if b not in touched)
    # Degrees are at most three for S and T. With the link ST, the
    # two-node determinant is at most eight. Search a rational alphabet
    # rather than evaluating an inverse. Floating components are grounded.
    solutions = []
    base = {source:Q(1),sink:Q(0)}
    for s,t in product(*(VALUES if k in touched else [Q(0)] for k in 'ST')):
        p = dict(base,S=s,T=t)
        if all(sum(p[a]-p[b] for b in near[a])==0 for a in 'ST'):
            solutions.append(p)
    assert len(solutions)==1
    p = solutions[0]
    currents = []
    for f,on in zip(TUBES[n],mask):
        a,b = sorted(ENDPOINTS[f],key=p.get,reverse=True)
        currents.append((a,b,(p[a]-p[b])*int(on)))
    volume = sum(q for a,b,q in currents if a==source)
    assert bool(volume)==(sink in touched)
    assert volume==sum(q for a,b,q in currents if b==sink)
    return currents,volume


def feed(flows,source,c):
    # Reconstruct concentrations from incoming streams, recursively.
    @cache
    def density(a):
        if a==source:
            return Q(c)
        above = [(u,q) for u,v,q in flows if v==a and q]
        mass = [density(u)*q for u,q in above]
        return sum(x-int(x/2) for x in mass)/sum(q for u,q in above)
    entering = tuple(density(a)*q if q else Q(0) for a,b,q in flows)
    trapped = tuple(int(v/2) for v in entering)
    outlet = sum(x-z for x,z,(_,v,q) in zip(entering,trapped,flows) if q and v!=source and v in 'LR')
    return entering,trapped,outlet


def hydraulic_checks():
    six = index('masks','wet')
    five = index('ledger','mask source C')
    for mask in product((0,1),repeat=6):
        flows,amount = hookup(mask,'L')
        body = tuple(q for a,b,q in flows)
        capture = tuple(int(2*q) for q in body)
        same(six.pop((compact(mask),)), 'a b c d x e outside coating conducts',
             *body,amount,compact(capture),int(bool(amount)))
        WATER[mask] = amount
        BATH[mask] = capture
    for mask in product((0,1),repeat=5):
        for s in 'LR':
            flows,q = hookup(mask,s)
            assert WATER.setdefault(mask,q)==q
            for c in (4,6,8):
                x,y,z = feed(flows,s,c)
                assert sum(y)+z==q*c
                same(five.pop((compact(mask),s,str(c))), 'water supplied a b c d e film waste',
                     q,q*c,*x,compact(y),z)
                BATH.setdefault((s,c),{})[mask] = y
    assert not six and not five


def draw(h):
    return bool(WATER[wet(h)])


def result(w,m,path):
    alive = [draw(h) for h in w.all]
    lost = [j for j,p in enumerate(alive,1) if not p]
    bad = alive[w.at:].count(False)
    steady = 0 if bad else (lost[-1] if lost else 0)+1
    when = alive.index(True)+1 if any(alive) else 0
    ticks = sum(min(h[i] for i in path)>0 for h in w.cyc)
    state = 'none' if ticks==0 else 'all' if ticks==len(w.cyc) else 'part'
    visits = w.tail.count(m)
    return MEASURE(int(bool(steady and visits)),when,steady,state,visits,
                   lost[0] if lost else 0,bad,len(w.cyc),ticks)


def sequence(states,actions,boundary):
    word = ''.join(actions)
    return WALK(states,word,boundary,states[boundary:],word[boundary:])


def payment(x,day):
    return x.all[day] if day<x.at else x.cyc[(day-x.at)%len(x.cyc)]


class System:
    def __init__(self,h,q,chain,wear,prices):
        self.C,self.Q,self.L = 3*h,3*q,wear
        self.n = len(chain)
        self.zero = NULL[self.n]
        self.listing = {}
        self.cache = {}
        order = TUBES[self.n]
        self.neighbors = [[order.index(k) for j,k in enumerate(chain) if abs(j-chain.index(c))==1]
                          for c in order]
        letters = dict(L='ac',R='bd',I='e')
        if self.n==6:
            letters.update(P='axd',Q='bxc')
        self.path = {k:tuple(order.index(c) for c in s) for k,s in letters.items()}
        self.fee = prices

    def bids(self,h,d=0):
        if h not in self.listing:
            self.listing[h] = {k:self.fee[k]+10*sum(h[i] for i in line)
                               for k,line in self.path.items() if min(h[i] for i in line)>0}
        if not d or 'I' not in self.listing[h]:
            return self.listing[h]
        a = self.listing[h].copy()
        a['I'] += 10*d
        return a

    def pick(self,h,d=0,exclude=''):
        bids = self.bids(h,d)
        if exclude in bids:
            bids = {k:v for k,v in bids.items() if k!=exclude}
        return min(bids,key=bids.get) if bids else '-'

    def tomorrow(self,old,direction,coat=None,alpha=False):
        coat = self.zero if coat is None else coat
        code = old,direction,coat,alpha
        if code in self.cache:
            return self.cache[code]
        early = [v-w+f for v,w,f in zip(old,self.L,coat)]
        for pos in self.path.get(direction,()):
            early[pos] += self.Q
        if alpha:
            early[4] += self.Q
        final = [min(self.C,max(0,v)) for v in early]
        for pos,v in enumerate(early):
            overflow = v-self.C
            while overflow>=6:
                for near in self.neighbors[pos]:
                    final[near] = min(self.C,final[near]+3)
                overflow -= 6
        self.cache[code] = tuple(final)
        return self.cache[code]

    def simulate(self,h,paint=None,d=0,exclude='',alpha=False):
        states,choices,memory = [],[],{}
        while h not in memory:
            memory[h] = len(states)
            states.append(h)
            choice = self.pick(h,d,exclude)
            choices.append(choice)
            ink = paint[wet(h)] if paint else None
            h = self.tomorrow(h,choice,ink,alpha)
        return sequence(states,choices,memory[h])
