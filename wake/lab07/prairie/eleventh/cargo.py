"""Five wet tubes. Fixed pressure, conservative advection and wall losses."""
from collections import namedtuple
from fractions import Fraction as F
from functools import cache
from itertools import permutations, product
from channels import Trace, loop, table, read

NAMES = 'abcde'
ORDER = [''.join(p) for p in permutations(NAMES) if p[0] < p[-1]]
LOSS = [(3,)*5]+[tuple(v if j==i else 3 for j in range(5)) for i in range(5) for v in (1,2)]
PATH = {'L':(0,2), 'R':(1,3), 'I':(4,), '-':()}
MODES = tuple(product('LR',(4,6,8)))
ZERO = (0,)*5
LINKS = (('S','L'),('S','R'),('T','L'),('T','R'),('S','T'))
Flow = namedtuple('Flow','water supplied incoming film waste')
Block = namedtuple('Block','n H q chain loss side k')
Result = namedtuple('Result','wet uses gaps length')


def blocks():
    n = 0
    for H in range(2,7):
        for rest in product(range(3,8),range(60),range(11),'LR',range(1,H)):
            n += 1
            yield Block(n,H,*rest)
    assert n==99000


def service(h):
    a,b,c,d,e = h
    return bool(a*b or c*d or e*(a*d+c*b))


def available(h,m):
    i,j = PATH[m]
    return bool(h[i] and h[j])


def label(h):
    return ''.join('0123456789ABCDEFGHI'[x] for x in h)


def profile(tr,m):
    tail = loop(tr)
    return Result(sum(available(h,m) for h in tail),tr.moves[tr.start:].count(m),
                  sum(not service(h) for h in tail),len(tail))


def verdict(r):
    if r.uses:
        if r.gaps:
            return 'b' if r.wet==r.length else 'c'
        return 'Y' if r.wet==r.length else 'p'
    return ('a' if r.wet==r.length else 's' if r.wet else 'z') if r.gaps else (
            'A' if r.wet==r.length else 'S' if r.wet else 'Z')


@cache
def mixing(mask,source,concentration):
    a,b,c,d,e = mask
    ds,dt = a+b+e,c+d+e
    det = ds*dt-e*e
    if det:
        s,t = F(a*dt+e*c,det),F(c*ds+e*a,det)
    else:
        s,t = F(a,ds) if ds else F(0),F(c,dt) if dt else F(0)
    assert ds*s==a+e*t and dt*t==c+e*s
    v = dict(S=s,T=t,L=F(1),R=F(0))
    if source=='R':
        v = {i:1-x for i,x in v.items()}
    sink = 'R' if source=='L' else 'L'
    arcs = {i:[] for i in v}
    water = {i:F(0) for i in v}
    for i,(a,b) in enumerate(LINKS):
        if not mask[i] or v[a]==v[b]:
            continue
        if v[a]<v[b]:
            a,b = b,a
        flux = v[a]-v[b]
        water[b] += flux
        arcs[a].append((i,b,flux))
    discharge = water[sink]
    stock = {i:F(0) for i in v}
    stock[source] = supply = concentration*discharge
    incoming,film = [F(0)]*5,[0]*5
    for a in sorted(v,key=v.get,reverse=True):
        if a==sink:
            continue
        volume = sum(x for i,b,x in arcs[a])
        assert volume==(discharge if a==source else water[a])
        for i,b,x in arcs[a]:
            incoming[i] = stock[a]*x/volume
            film[i] = incoming[i]//2
            stock[b] += incoming[i]-film[i]
    assert supply==sum(film)+stock[sink]
    assert bool(discharge)==service(mask)
    return Flow(discharge,supply,tuple(incoming),tuple(film),stock[sink])


MASKS = tuple(product((0,1),repeat=5))
FILMS = {pair: {mask:mixing(mask,*pair).film for mask in MASKS} for pair in MODES}


def ledger():
    for mask in MASKS:
        for pair in MODES:
            f = mixing(mask,*pair)
            assert f.water==mixing(mask,'L',4).water
            yield (label(mask), *pair,f.water,f.supplied,*f.incoming,label(f.film),f.waste)


def dawn(b):
    wear = LOSS[b.loss]
    top = 3*b.H
    before = tuple(top if i==4 else top-(b.k-1)*w if i in PATH[b.side] else w for i,w in enumerate(wear))
    broken = tuple(x-w for x,w in zip(before,wear))
    assert min(broken)>=0 and service(before) and not service(broken)
    assert available(broken,b.side) and broken[4]
    return before,broken


def choose(h,t,forbid=''):
    a,b,c,d,e = h
    l = 10*(a+c) if a*c and forbid!='L' else 1000
    r = 10*(b+d)+1 if b*d and forbid!='R' else 1000
    i = 10*(e+t)+5 if e and forbid!='I' else 1000
    if min(l,r,i)==1000:
        return '-'
    return 'L' if l<min(r,i) else 'R' if r<i else 'I'


def coating(h,mode):
    if mode is None:
        return ZERO
    a,b,c,d,e = h
    return FILMS[mode][a>0,b>0,c>0,d>0,e>0]


def except_on(paint,m):
    return tuple(0 if j in PATH[m] else x for j,x in enumerate(paint))


class Bed:
    def __init__(self,b):
        self.spec = b
        self.cap = b.H*3
        self.supply = b.q*3
        self.wear = LOSS[b.loss]
        seq = [NAMES.index(c) for c in ORDER[b.chain]]
        self.adj = tuple(zip(seq,seq[1:]))
        self.memory = {}

    def settle(self,h,m,paint=ZERO):
        key = h,m,paint
        ans = self.memory.get(key)
        if ans is not None:
            return ans
        cap = self.cap
        route = PATH[m]
        raw = [max(0,x+z-w+self.supply*(j in route))
               for j,(x,z,w) in enumerate(zip(h,paint,self.wear))]
        sent = [3*((x-cap)//6) if x>cap else 0 for x in raw]
        for j,k in self.adj:
            raw[j] += sent[k]
            raw[k] += sent[j]
        out = tuple(min(x,cap) for x in raw)
        self.memory[key] = out
        return out

    def walk(self,h,t,mode=None,ban='',divert=''):
        seen,moves = {},[]
        while h not in seen:
            seen[h] = len(moves)
            m = choose(h,t,ban)
            moves.append(m)
            film = coating(h,mode)
            if divert:
                film = except_on(film,divert)
            h = self.settle(h,m,film)
        assert len(seen)<=(self.cap+1)**5
        return Trace(tuple(seen),''.join(moves),seen[h])


def probes(bed,t,mode,m,tr):
    # Per dawn, bits 1,2,4 denote disappearance, dependence, direct reception.
    for h in loop(tr):
        no = bed.walk(h,t)
        ban = bed.walk(h,t,mode,ban=m)
        off = bed.walk(h,t,mode,divert=m)
        yield int(not profile(no,m).wet)+2*int(bool(profile(ban,m).gaps))+4*int(not profile(off,m).wet)


def paired(bed,t,h,after,u):
    b = bed.spec
    m = b.side
    base = profile(u,m)
    assert u.moves.count(m)==1 and not base.wet
    row = [b.n,t,u.start,base.gaps,base.length]
    trials = []
    for mode in MODES:
        assert coating(h,mode)==ZERO
        w = bed.walk(h,t,mode)
        assert w.states[:2]==(h,after) and w.moves[0]==u.moves[0]==m
        out = profile(w,m)
        key = verdict(out)
        if key=='Y':
            checks = ''.join(map(str,probes(bed,t,mode,m,w)))
            trials.append((b.n,t,*mode,w.start,out.length,out.uses,checks))
            key = 'D' if set(checks)=={'7'} else 'J' if '7' in checks else 'Y'
        row.append(key)
    return row,trials


def screen(bed):
    b = bed.spec
    m = b.side
    before,h = dawn(b)
    assert h==bed.settle(before,'-')
    after = bed.settle(h,m)
    tests = []
    targets,trials = [],[]
    for t in range(1+bed.cap):
        pick = choose(h,t)
        if pick=='I':
            tests.append('I')
            continue
        assert pick==m
        if not service(after):
            tests.append('N')
            continue
        alt = bed.walk(h,t,ban=m)
        if any(map(service,alt.states)):
            tests.append('B')
            continue
        u = bed.walk(h,t)
        assert u.moves[0]==m and u.states[1]==after
        score = profile(u,m)
        if score.uses:
            tests.append('F')
        elif u.moves.count(m)>1:
            tests.append('T')
        elif score.wet:
            tests.append('W')
        else:
            tests.append('x' if score.gaps else 'X')
            row,probed = paired(bed,t,h,after,u)
            targets.append(row)
            trials.extend(probed)
    return (b.n,b.H,b.q,ORDER[b.chain],label(bed.wear),b.side,b.k,''.join(tests)),targets,trials


def parts(name,columns,rows,stop=3500000):
    chunk,size,page = [],0,1
    for row in rows:
        cost = sum(len(str(x))+1 for x in row)
        if chunk and cost+size>stop:
            yield name+str(page)+'.tsv',table(columns,chunk)
            chunk,size,page = [],0,page+1
        chunk.append(row)
        size += cost
    yield name+str(page)+'.tsv',table(columns,chunk)


def rows(name):
    from channels import BASE
    i = 1
    while (BASE/(name+str(i)+'.tsv')).exists():
        yield from read(name+str(i)+'.tsv')
        i += 1
    assert i>1


def tables():
    output = {'ledger.tsv':table('mask source C water supplied a b c d e film waste',ledger())}
    grid,focus,exam = [],[],[]
    count = 0
    for b in blocks():
        info,targets,trials = screen(Bed(b))
        count += len(info[-1])
        grid.append(info)
        focus.extend(targets)
        exam.extend(trials)
    assert count==1485000 and count*len(MODES)==8910000
    output.update(parts('grid','n H q chain wear m k tests',grid))
    output.update(parts('focus','n t start gaps period L4 L6 L8 R4 R6 R8',focus))
    output.update(parts('exam','n t source C start period uses bits',exam))
    return output
