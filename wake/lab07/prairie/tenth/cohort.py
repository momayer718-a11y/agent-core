"""Calendar pairs, treatment histories and a bottleneck proof for repeated shocks."""
from collections import Counter,namedtuple
from heapq import heappush,heappop
from math import lcm
from bed import Bed,EDGES,BETA,cycle,at,pack,loss,compare,read,tsv,live
from census import ORDERS

NEVER = 10**9
Link = namedtuple('Link','index row spec bed pre normal start W U new')
Test = namedtuple('Test','trace outcome delta')
Bound = namedtuple('Bound','gap path')
LABELS = 'id device initial loops kind shift dawn w_size u_size w_key u_key x e x_before fresh routes'
RESULTS = ('id days win tie lose mixed equal_delta dx_win dx_tie dx_lose dx_mixed '
           'both_broke both_stable faster same slower dx_both dx_faster dx_same dx_slower')
EXPOSURE = 'id W U hold_W hold_U restore_W restore_U sW rW rU'
PROOF = 'id sW rW rU'
SPECIAL = 'trial state orbit count s r block_s block_r'


def device(b):
    return b.spec


def convert(row):
    return (ORDERS[int(row['chain'])],row['slow'],
            *(int(row[k]) for k in 'j l t H q wear'.split()))


def reachable(b,h,allowed):
    assert not live(h)
    todo,seen = [h],{h}
    for z in todo:
        for m in b.price(z):
            if m in allowed:
                t = b.step(z,m)
                if live(t):
                    return True
                if t not in seen:
                    todo.append(t)
                    seen.add(t)
    return False


def tags(b,w,pre,norm,e):
    z = w.states[0]
    score = loss(w)
    assert score.failed==1 and score.stable
    assert (score.first,score.stable)==(int(e['first']),int(e['stable']))
    old = set(pre.moves+norm.moves)
    novel = set(w.moves[:score.first-1])-old-{'-'}
    open_old = set(b.price(z)) & old
    joint = bool(open_old and novel and not reachable(b,z,old) and
                 not any(reachable(b,tuple(a if i in BETA[m] else 0 for i,a in enumerate(z)),BETA)
                         for m in open_old))
    main = joint and set(b.price(z))=={'I'}
    assert (joint,main)==(int(e['joint']),int(e['main']))
    return ''.join(k for k in BETA if k in novel) or '-'


def cohort():
    prev = None
    for n,row in enumerate(read('lineage.tsv'),1):
        spec = convert(row)
        if spec!=prev:
            Bed.step.cache_clear()
            Bed.choose.cache_clear()
            b = Bed(*spec)
            pre = b.roll((b.max,)*6,True)
            prev = spec
        normal = b.roll(cycle(pre)[int(row['cut'])])
        assert b.promise(normal)
        h = cycle(normal)[int(row['phase'])]
        assert pack(h)==row['before']
        W,U = b.roll(b.day(h,True)),b.roll(b.day(h))
        assert U.mu==0 and all(live(x) for x in U.states+cycle(W))
        new = tags(b,W,pre,normal,row)
        yield Link(n,row,spec,b,pre,normal,h,W,U,new)


def cyclic(seq,i):
    return seq[i%len(seq)]


def status(seq,k):
    mark = {bool(h[k]) for h in seq}
    return 'w' if mark=={True} else 'd' if mark=={False} else 'm'


def string(n):
    return 'inf' if n==NEVER else n


def critical_path(h,parents):
    gaps = []
    while parents[h][0] is not None:
        h,g,loop = parents[h]
        gaps.append(str(g)+('*' if loop else ''))
    return ','.join([str(parents[h][1])]+gaps[::-1])


class Study:
    def __init__(self,bed):
        self.b = bed
        self.memo = {}
        self.bounds = {}

    def single(self,h):
        if h not in self.memo:
            no,yes = self.b.day(h,True),self.b.day(h)
            tr = self.b.roll(no)
            self.memo[h] = Test(tr,loss(tr),tuple(y-z for y,z in zip(yes,no)))
        return self.memo[h]

    def gaps(self,seq):
        # Canonical phase zero makes the certificate independent of the cut.
        root = min(seq)
        if root in self.bounds:
            return self.bounds[root]
        pos = seq.index(root)
        start = seq[pos:]+seq[:pos]
        queue = []
        parent = {}
        width = {}
        s = r = None
        for i,h in enumerate(start):
            parent[h] = None,i,False
            width[h] = NEVER
            heappush(queue,(-NEVER,h))
        while queue:
            value,h = heappop(queue)
            margin = -value
            if width[h]!=margin:
                continue
            tr,hit,_ = self.single(h)
            if not s and hit.failed:
                s = Bound(min(margin+1,NEVER),critical_path(h,parent))
            if not hit.stable:
                r = Bound(min(margin+1,NEVER),critical_path(h,parent))
                break
            for k,t in enumerate(tr.states):
                # A transient morning occurs once. Loop mornings may wait extra laps.
                new = margin if k>=tr.mu else min(margin,k)
                if new>width.get(t,-1):
                    width[t] = new
                    parent[t] = h,k,k>=tr.mu
                    heappush(queue,(-new,t))
        assert s and r and 1<=r.gap<=s.gap
        assert len(width)<=(self.b.max//3+1)**5*(self.b.max+1)
        self.bounds[root] = s,r
        return s,r

    def pair(self,link,W,U):
        a,z = [self.single(h) for h in W],[self.single(h) for h in U]
        p = lcm(len(W),len(U))
        diff,dx,speed,same = Counter(),Counter(),Counter(),Counter()
        both = 0
        for i in range(p):
            j = i+link.W.mu
            x,y = cyclic(a,i),cyclic(z,j)
            sign = compare(x.outcome,y.outcome)
            diff[sign] += 1
            if x.delta==y.delta:
                dx[sign] += 1
            if x.outcome.failed==y.outcome.failed==1:
                both += 1
                l,r = x.outcome.stable,y.outcome.stable
                if l and r:
                    s = '+' if l<r else '-' if l>r else '='
                    speed[s] += 1
                    if x.delta==y.delta:
                        same[s] += 1
        count = lambda c:tuple(c[k] for k in '+=-?')
        score = (link.index,p,*count(diff),dx.total(),*count(dx),both,speed.total(),
                 *count(speed)[:3],same.total(),*count(same)[:3])
        sW,rW = self.gaps(W)
        sU,rU = self.gaps(U)
        assert sU.gap==NEVER and rW.gap<=rU.gap
        types = lambda runs:''.join(e.outcome.kind for e in runs)
        hold = lambda runs:int(all(not e.outcome.failed for e in runs))
        restore = lambda runs:int(all(e.outcome.stable for e in runs))
        assert not hold(z)
        assert hold(a) or sW.gap==NEVER
        assert restore(a) or rW.gap==NEVER
        assert restore(z) or rU.gap==NEVER
        profile = (link.index,types(a),types(z),hold(a),hold(z),restore(a),restore(z),
                   string(sW.gap),string(rW.gap),string(rU.gap))
        cert = (link.index,sW.path,rW.path,rU.path)
        return score,profile,cert


def specials():
    from bed import roots,unpack
    for o in roots():
        study = Study(o.bed)
        t = Counter(r['end'] for r in read('exhibits.tsv')
                    if r['schedule']=='for' and r['arm']=='W' and r['trial']==o.trial)
        for k,n in sorted(t.items()):
            w = cycle(o.bed.roll(unpack(k)))
            s,r = study.gaps(w)
            yield o.trial,k,pack(min(w)),n,string(s.gap),string(r.gap),s.path,r.path


def computations():
    initial,loops = {},{}
    last = None
    for row in cohort():
        i = row.index
        W,U = cycle(row.W),cycle(row.U)
        if row.spec!=last:
            device_id = i
            initial,loops = {},{}
            study = Study(row.bed)
            last = row.spec
        same = initial.setdefault(row.start,i)
        pair = loops.setdefault((min(W),min(U)),i)
        dawn = row.W.mu+1
        align = U[row.W.mu%len(U)]
        shift = (U.index(W[0])-row.W.mu)%len(U) if W[0] in U else -1
        kind = ('new' if shift<0 else 'equal' if not shift else 'shift')
        assert (align==W[0])==(kind=='equal') and at(row.U,dawn-1)==align
        data = (i,device_id,same,pair,kind,shift,dawn,len(W),len(U),pack(min(W)),pack(min(U)),
                status(W,4),status(W,5),status(row.W.states,4),row.new,
                ''.join(m for m in BETA if m in row.W.moves[row.W.mu:]))
        yield data,*study.pair(row,W,U)


def tables(progress=None):
    tags,calendars,breaks,witnesses = [],[],[],[]
    for n,(a,b,c,d) in enumerate(computations(),1):
        tags.append(a)
        calendars.append(b)
        breaks.append(c)
        witnesses.append(d)
        if progress and n%5000==0:
            progress(n)
    assert len(tags)==48555
    return {'circuits.tsv':tsv(LABELS,tags),'calendar.tsv':tsv(RESULTS,calendars),
            'repeat.tsv':tsv(EXPOSURE,breaks),'bounds.tsv':tsv(PROOF,witnesses),
            'special.tsv':tsv(SPECIAL,specials())}
