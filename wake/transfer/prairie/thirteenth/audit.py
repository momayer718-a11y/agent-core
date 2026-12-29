"""Independent rational dynamics in link coordinates, with explicit label orbits."""
from collections import Counter,defaultdict,namedtuple
from itertools import combinations,permutations
from functools import lru_cache
from fractions import Fraction as Q
from pathlib import Path

DIR = Path(__file__).resolve().parent
E = tuple(range(9))
V = tuple(range(6))
DATA = ('03 04 05 13 14 15 23 24 25','01 02 03 12 14 25 34 35 45')
Step = namedtuple('Step','d speed p on off rivals flow resist options certain')
Point = namedtuple('Point','p on off n certain flow resist')
MAX = 511


def bit(k):
    return 256>>k


def word(x):
    return f'{x:09b}'


def edge_name(edge):
    return ''.join(map(str,edge))


def members(mask):
    return [k for k in E if mask&bit(k)]


def first(seq,key):
    return next((k for k,v in enumerate(seq) if key(v)),-1)


def union(items):
    m = 0
    for i in items:
        m |= i
    return m


class Table:
    def __init__(self,name):
        self.name = name
        self.s = (DIR/(name+'.csv')).read_text(encoding='utf-8').splitlines()
        self.n = 1

    def check(self,*fields):
        y = ','.join(map(str,fields))
        if self.n>=len(self.s) or self.s[self.n]!=y:
            raise ValueError(self.name,self.n,self.s[self.n:self.n+1],y)
        self.n += 1

    def close(self):
        assert self.n==len(self.s),(self.name,self.n,len(self.s))
        return self.n-1


def add(dest,row):
    for j,v in enumerate(row):
        dest[j] += v


def tabulate(name,data):
    table = Table(name)
    for k,r in sorted(data.items()):
        table.check(*k,*(r[j] for j in range(len(r))))
    table.close()


class Frame:
    def __init__(self,kind):
        self.kind = kind
        self.pairs = [tuple(map(int,z)) for z in DATA[kind=='B'].split()]
        self.inc = [[(e,1 if i==a else -1) for e,(a,b) in enumerate(self.pairs) if i in (a,b)] for i in V]
        self.options = [tuple(union(bit(k) for k,s in inc if mask&bit(k))
                              for mask in range(512)) for inc in self.inc]
        self.initial = tuple(tuple(sorted(set(c))) for c in self.options)
        self.symmetry = []
        for order in permutations(V):
            edges = [tuple(sorted((order[i],order[j]))) for i,j in self.pairs]
            if set(edges)==set(self.pairs):
                remap = tuple(self.pairs.index(ij) for ij in edges)
                direct = tuple(union(bit(remap[k]) for k in members(m)) for m in range(512))
                inverse = [0]*512
                for i,m in enumerate(direct):
                    inverse[m] = i
                reverse = tuple(inverse)
                self.symmetry.append((order,remap,direct,reverse))
        self.paths = lru_cache(None)(self.compute)
        self.canon = lru_cache(None)(self.canonical)
        self.latch = lru_cache(4096)(self.latches)

    def canonical(self,mask,root,store):
        return min((fwd[mask],o[root],o[store] if store>=0 else -1,k)
                   for k,(o,edge,fwd,rev) in enumerate(self.symmetry))

    def gradient(self,u):
        return tuple(u[j]-u[i] for i,j in self.pairs)

    def node_sum(self,series):
        return tuple(sum(sign*series[k] for k,sign in row) for row in self.inc)

    def connected(self,m):
        reachable = set([0])
        for step in V:
            reachable |= {i for k in members(m) if reachable.intersection(self.pairs[k])
                          for i in self.pairs[k]}
        return len(reachable)==6

    def latches(self,candidates):
        on = off = 0
        for k,(i,j) in enumerate(self.pairs):
            both = candidates[i]+candidates[j]
            if all(bit(k)&m for m in both):
                on |= bit(k)
            if not any(bit(k)&m for m in both):
                off |= bit(k)
        return on,off

    def observe(self,choices,rivals,d,measurement):
        # Edge equation, checked for every pair of partial assignments.
        trial = [{m:sum(sign*d[e] for e,sign in row if bit(e)&m) for m in choices[i]}
                 for i,row in enumerate(self.inc)]
        allowed = [set(bank) for bank in choices]
        for k,(i,j) in enumerate(self.pairs):
            support = [(a,b) for a,u in trial[i].items() for b,v in trial[j].items()
                       if (a^b)&bit(k)==0 and v-u==measurement[k]]
            allowed[i].intersection_update(a for a,b in support)
            allowed[j].intersection_update(b for a,b in support)
        choices = tuple(tuple(sorted(c)) for c in allowed)
        # Compare complete graphs directly in link coordinates. Only nonzero
        # strains matter at this instant. No local choice list enters this part.
        active = union(bit(k) for k,u in enumerate(d) if u)
        equal = {}
        for m in {r&active for r in rivals}:
            net = self.node_sum([d[k] if bit(k)&m else 0 for k in E])
            equal[m] = self.gradient(net)==measurement
        return choices,tuple(r for r in rivals if equal[r&active])

    def compute(self,w,root,store,tag,t0,special):
        # Q is a rational number. d, speed and transfer are oriented j minus i.
        p = tuple(Q(i==store) for i in V)
        d = speed = self.gradient([Q(i==root) for i in V])
        choices = self.initial
        rivals = tuple(range(512))
        path = []
        for t in range(25):
            on,off = self.latch(choices)
            assert w in rivals and not on&~w and not off&w
            assert all(self.options[i][w] in choices[i] for i in V)
            burst = t==t0
            def running(k):
                return (t<24 and on&bit(k) and not (tag=='wait' and t<6)
                        and not (tag=='O' and burst and special==k))
            def reacts(k):
                if tag=='smooth' or (tag=='H' and t>=t0):
                    return False
                if tag=='G' and burst and special==k:
                    return False
                return tag!='I' or t<t0 or (burst and special==k)
            transfer = tuple(a/4 if running(k) else 0 for k,a in enumerate(self.gradient(p)))
            friction = tuple(4*abs(q)*speed[k] if q and reacts(k) else 0
                             for k,q in enumerate(transfer))
            flow = union(bit(k) for k,q in enumerate(transfer) if q)
            resist = union(bit(k) for k,q in enumerate(friction) if q)
            certain = MAX^union(MAX^r for r in rivals)
            path.append(Step(d,speed,p,on,off,rivals,flow,resist,choices,certain))
            if t==24:
                break
            p = tuple(a+b for a,b in zip(p,self.node_sum(transfer)))
            assert sum(p)==int(store>=0) and min(p)>=0
            drag = self.node_sum(friction)
            if resist:
                loss = sum(friction[k]*speed[k] for k in members(resist))
                assert loss>0 and sum(q*q for q in drag)<=6*loss
            # Link-Laplacian update. No absolute plate coordinates are evolved.
            elastic = [u if bit(k)&w else 0 for k,u in enumerate(d)]
            load = self.gradient(tuple(u+v for u,v in zip(self.node_sum(elastic),drag)))
            next_speed = tuple(u+Q(a,8) for u,a in zip(speed,load))
            if on|off!=MAX:
                obs = tuple(8*(v-u)-b for u,v,b in zip(speed,next_speed,self.gradient(drag)))
                choices,rivals = self.observe(choices,rivals,d,obs)
            speed = next_speed
            d = tuple(a+b for a,b in zip(d,speed))
        return path

    def run(self,w,r,k,tag='F',t=-1,special=-1):
        a,b,c,rep = self.canon(w,r,k)
        order,emap,direct,rev = self.symmetry[rep]
        focal = emap[special] if special!=-1 else -1
        if tag=='H':
            focal = -1
        path = self.paths(a,b,c,tag,t,focal)
        return Run(self,path,order,rev)

    def unpack(self,edges,total):
        x = [None]*6
        x[0] = 0
        for step in V:
            for (i,j),d in zip(self.pairs,edges):
                if x[i] is not None:
                    x[j] = x[i]+d
                elif x[j] is not None:
                    x[i] = x[j]-d
            if None not in x:
                break
        shift = (total-sum(x))/6
        assert self.gradient(x)==edges
        return tuple(u+shift for u in x)


class Run:
    def __init__(self,f,path,order,rev):
        self.f,self.raw,self.order,self.rev = f,path,order,rev
        self.series = [Point(tuple(s.p[i] for i in order),rev[s.on],rev[s.off],
                             len(s.rivals),rev[s.certain],rev[s.flow],rev[s.resist]) for s in path]
        self.last = self.series[-1]
        self.whole = int(self.last.on|self.last.off==MAX)
        self.used = union(s.flow for s in self.series)

    def values(self,t,speed=False):
        row = self.raw[t]
        x = self.f.unpack(row.speed if speed else row.d,1 if speed else 1+t)
        return tuple(x[i] for i in self.order)

    def family(self,t=24):
        return tuple(sorted(self.rev[m] for m in self.raw[t].rivals))

    def options(self,t,i):
        return sorted(self.rev[m] for m in self.raw[t].options[self.order[i]])

    def first_water(self):
        return tuple(first(self.series,lambda s:s.p[i]) for i in V)

    def error(self):
        error = (sum(p*p for p in self.last.p)-Q(1,6))*6*16**24
        assert error.denominator==1
        return int(error)

    def proof(self):
        if self.whole:
            return 'full','-'
        rivals = self.family()
        if len(rivals)<2 or self.last.on!=self.last.certain:
            return 'open','-'
        frozen = not any(self.last.on&bit(k) and a for k,a in enumerate(self.f.gradient(self.last.p)))
        # Instead of neighbor counts, test every basis vector of the space
        # constant on each equal-state cell against the graph Laplacians.
        vectors = [self.values(24),self.values(24,True)]
        if not frozen:
            vectors.append(self.last.p)
        colors = list(zip(*vectors))
        classes = list(dict.fromkeys(colors))
        labels = ''.join(str(classes.index(c)) for c in colors)
        for target in classes:
            vector = [int(c==target) for c in colors]
            edges = self.f.gradient(vector)
            def projected(m):
                return self.f.node_sum([e if bit(k)&m else 0 for k,e in enumerate(edges)])
            maps = {projected(m) for m in rivals}
            if len(maps)!=1:
                return 'open','-'
            if not frozen:
                maps.add(projected(self.last.on))
            for a in maps:
                if len(set(zip(colors,a)))!=len(classes):
                    return 'open','-'
        return ('still' if frozen else 'moving'),labels

def as_str(items):
    return ' '.join(map(str,items))


def full_grid(frames):
    base,cert = Table('baseline'),Table('certificates')
    examples = {}
    totals,growth = defaultdict(Counter),defaultdict(Counter)
    original = []
    counts = Counter()
    for name,f in frames.items():
        cases = Table('cases_'+name.lower())
        for w in range(512):
            connected = f.connected(w)
            for r in V:
                q = f.run(w,r,-1)
                bare = q.last
                base.check(name,word(w),r,int(connected),word(bare.on),word(bare.off),bare.n)
                # The six-dimensional recurrence needs at most six matrix actions.
                assert q.family(6)==q.family()
                if not connected:
                    continue
                cohort = 'settled' if q.whole else 'open'
                assert q.whole==(bare.n==1)
                unknown = MAX^(bare.on|bare.off)
                if unknown:
                    original.append((name,w,r,unknown))
                for k in V:
                    key = name,word(w),r,k,cohort
                    no = f.run(w,r,k,'smooth')
                    yes = f.run(w,r,k)
                    assert all((a.on,a.off,a.n)==(b.on,b.off,b.n)
                               for a,b in zip(q.series,no.series))
                    t = first(yes.series,lambda s:s.flow)
                    flow,resist = (0,0) if t<0 else (yes.series[t].flow,yes.series[t].resist)
                    if t>=0:
                        assert yes.series[:t]==no.series[:t] and not flow&yes.series[t-1].on
                        assert yes.series[t].p==no.series[t].p
                    decided = first(yes.series,lambda s:s.on|s.off==MAX)
                    wired = first(yes.series,lambda s:s.on==w)
                    unique = first(yes.series,lambda s:s.n==1)
                    used = yes.used&unknown
                    use_time = first(yes.series,lambda s:s.flow&unknown)
                    x,y = no.first_water(),yes.first_water()
                    old,new = no.error(),yes.error()
                    status = Counter()
                    for i in V:
                        if i==k:
                            continue
                        if x[i]==y[i]:
                            status['empty' if x[i]<0 else 'same'] += 1
                        elif min(x[i],y[i])<0:
                            status['nonempty' if x[i]<0 else 'smooth_only'] += 1
                        elif x[i]<y[i]:
                            status['late'] += 1
                        else:
                            status['early'] += 1
                    row = (*key,t,word(flow),word(resist),decided,wired,unique,word(yes.last.on),
                           word(yes.last.off),yes.last.n,word(used),use_time,as_str(x),as_str(y),
                           old,new,0,0,0,0)
                    cases.check(*row)
                    if unknown:
                        proof = yes.proof()
                        cert.check(*key[:4],word(yes.last.on),as_str(map(word,yes.family())),*proof)
                        assert proof[0]!='open'
                        counts[proof[0]] += 1
                        counts['used'] += bool(used)
                        appropriate = dict(resolved=yes.whole,failed_active=not yes.whole and resist,
                                           used=used,observer_only=not yes.whole and unique>=0,
                                           late=status['late']+status['smooth_only'],worse=new>old,
                                           same_origin=k==r,dry_start=t<0)
                        for label,test in appropriate.items():
                            if test:
                                examples.setdefault(label,row)
                    elif not yes.whole:
                        examples.setdefault('regressed',row)
                    for group in ('any','same' if r==k else 'other'):
                        add(totals[name,cohort,group],(1,yes.whole,wired>=0,unique>=0,
                            unique>=0 and not yes.whole,t>=0,bool(resist),bool(used),
                            *(status[s] for s in ('early','same','late','empty','nonempty','smooth_only')),
                            new<old,new==old,new>old,0,0,0,0))
                    for mode,a in (('bare',q),('dry',q),('smooth',no),('loaded',yes)):
                        for j in (0,1,2,3,6,12,24):
                            z = a.series[j]
                            past = a.series[:j]
                            add(growth[name,cohort,mode,j],(1,z.on|z.off==MAX,z.on==w,z.n==1,
                                z.on.bit_count(),z.off.bit_count(),sum(bool(v.flow) for v in past),
                                sum(bool(v) for v in z.p),any(v.flow&unknown for v in past)))
        print('base and service',name,cases.close(),flush=True)
    ex = Table('examples')
    for label,row in sorted(examples.items()):
        ex.check(label,*row)
    ex.close()
    tabulate('outcomes',totals)
    tabulate('timecourse',growth)
    assert base.close()==6144 and cert.close()==2880 and len(original)==480
    assert counts==dict(used=1068,full=1416,still=180,moving=1284)
    print('permanence and service',dict(counts),flush=True)
    return original

def fork_evidence(f,t,e,unknown,a):
    # Compute five first-passage times for every target, without requiring
    # that a target has already appeared in the factual event table.
    candidates = []
    for j in members(unknown):
        bit_j = bit(j)
        gates = {tag:first(run.series,lambda p:p.on&bit_j) for tag,run in a.items()}
        u = gates['F']
        if not t<u<24 or gates['I']!=u:
            continue
        if any(0<=gates[arm]<=u for arm in 'GOH'):
            continue
        left,right = f.pairs[j]
        def signed(arm):
            z = a[arm].series[u]
            return (z.p[left]-z.p[right])/4 if z.flow&bit_j else 0
        q,y = signed('F'),signed('I')
        if q*y<=0:
            continue
        target = right if q>0 else left
        # With a dry receiver and nonnegative volumes, its new level is the
        # sum of all incoming transfers. Equality checks a single supplier.
        def first_drop(tag):
            h = a[tag].series
            return h[u].p[target]==0 and h[u+1].p[target]==abs(signed(tag))
        strong = (first_drop('F') and first_drop('I') and
                  not any(a[tag].series[u+1].p[target] for tag in 'GOH'))
        far = set(f.pairs[e]).isdisjoint(f.pairs[j])
        observed = [first(a[tag].series,lambda p:p.certain&bit_j) for tag in 'FI']
        candidates.append((u,edge_name(f.pairs[j]),target,int(far),int(strong),abs(q),abs(y),
                           *observed,gates['G'],first(a['G'].series,lambda p:p.flow&bit_j),
                           first(a['G'].series,lambda p:p.p[target]),gates['O'],gates['H']))
    return sorted(candidates)


def record_examples(examples):
    sample = Table('first_cases')
    lines = Table('flows')
    for label,(key,target,runs) in sorted(examples.items()):
        sample.check(label,*key,*target)
        for name,run in runs.items():
            for t,z in enumerate(run.series):
                p = [x*4**t for x in z.p]
                x = [a*2**(t*t+2*t) for a in run.values(t)]
                assert all(a.denominator==1 for a in x+p)
                lines.check(label,name,t,word(z.on),word(z.off),z.n,word(z.flow) if t<24 else '-',
                            word(z.resist) if t<24 else '-',*map(int,p+x))
    sample.close()
    lines.close()


def forks(frames,original):
    records = Table('events')
    pairs = Table('links')
    runs = Table('by_case')
    examples = {}
    totals = defaultdict(Counter)
    groups = defaultdict(Counter)
    lag = Counter()
    for name,w,r,unknown in original:
        f = frames[name]
        for k in V:
            primary = f.run(w,r,k)
            root = name,word(w),r,k
            h = primary.series
            t0 = first(h,lambda s:s.flow)
            by_trial = {kind:[0]*16 for kind in ('first','later')}
            launches = [(first(h,lambda s:s.on&bit(e)),e) for e in members(w)]
            for t,e in sorted(launches):
                if not 1<=t<24 or not h[t].flow&bit(e):
                    continue
                a = {'F':primary}
                for arm in 'GOIH':
                    a[arm] = f.run(w,r,k,arm,t,e)
                    branch = a[arm]
                    assert h[:t]==branch.series[:t] and h[t].p==branch.series[t].p
                    assert primary.raw[t].d==branch.raw[t].d
                    assert primary.raw[t+1].options==branch.raw[t+1].options
                    assert primary.family(t+1)==branch.family(t+1)
                    if arm!='O':
                        assert h[t+1].p==branch.series[t+1].p
                batch = 'first' if t==t0 else 'later'
                key = (*root,t,edge_name(f.pairs[e]),batch)
                matches = fork_evidence(f,t,e,unknown,a)
                for target in matches:
                    pairs.check(*key,*target)
                    u,other,receiver,far,strong = target[:5]
                    labels = []
                    if far:
                        labels.append(batch+'_strict')
                        lag[u-t] += 1
                        assert target[5]==target[6] and target[7]==u and target[8]==u
                        assert target[9]==target[10]==target[12]==u+1 and target[13]==-1
                        assert [q.whole for q in a.values()]==[1,1,1,1,0]
                        if strong:
                            labels.append(batch+'_strong')
                        if u>t+2:
                            labels.append(batch+'_slow')
                        if target[9]<0:
                            labels.append(batch+'_pending')
                    else:
                        labels.append(batch+'_near')
                    if r==k:
                        labels.append('same')
                        assert not far and batch=='later' and [q.whole for q in a.values()]==[1,1,0,1,0]
                    for label in labels:
                        examples.setdefault(label,(key,(u,other,receiver),a))
                distant = [z for z in matches if z[3]]
                adjacent = [z for z in matches if not z[3]]
                properties = (int(bool(distant)),int(any(z[4] for z in distant)),
                              int(bool(adjacent)),int(any(z[4] for z in adjacent)))
                i,j = f.pairs[e]
                v = primary.values(t,True)
                locks = [z.last.on for z in a.values()]
                solved = [z.whole for z in a.values()]
                carried = [z.used&unknown for z in a.values()]
                damping = int(bool(h[t].resist&bit(e)))
                records.check(*key,abs(h[t].p[i]-h[t].p[j])/4,v[j]-v[i],damping,
                              *map(word,locks),*solved,*map(word,carried),*properties)
                if solved[1]>solved[0]:
                    examples.setdefault(batch+'_reverse',(key,('-','-','-'),a))
                vals = (1,damping,*properties,any(z[9]>z[0] for z in distant),
                        any(z[9]<0 for z in distant),any(z[10]<0 for z in distant),
                        any(z[7]<z[0] for z in distant),solved[0]>solved[1],solved[0]<solved[1],
                        *(bool(item[i]&~item[1-i]) for item in (locks,carried) for i in (0,1)))
                add(by_trial[batch],vals)
            for batch,row in by_trial.items():
                runs.check(*root,batch,*row)
                add(groups[name,batch],(1,*map(bool,row)))
                for scope in ('same' if r==k else 'other','all'):
                    add(totals[name,scope,batch],row)
    record_examples(examples)
    tabulate('paired',totals)
    tabulate('by_group',groups)
    assert records.close()==8028 and pairs.close()==1416 and runs.close()==5760
    assert lag=={2:432,3:12}
    print('forks and strict remote lags',dict(lag),flush=True)


ALL_PAIRS = tuple(combinations(V,2))


def encode(edges):
    return ''.join('1' if e in edges else '0' for e in ALL_PAIRS)


def transform(order,ij):
    return tuple(sorted(order[i] for i in ij))


def labelled(frames):
    layouts = {}
    for nine in combinations(ALL_PAIRS,9):
        degree = Counter(i for e in nine for i in e)
        if any(degree[i]!=3 for i in V):
            continue
        # Determine the type by testing for triangles. Find a map from labelled
        # vertices into the fixed frame, starting at the other end of the order.
        graph = frozenset(nine)
        triangles = any(set(combinations(triple,2)).issubset(graph)
                        for triple in combinations(V,3))
        f = frames['B' if triangles else 'A']
        mapping = next(p for p in permutations(reversed(V))
                       if all(transform(p,ij) in f.pairs for ij in nine))
        reverse = [mapping.index(i) for i in V]
        pairs = tuple(transform(reverse,e) for e in f.pairs)
        layouts[encode(graph)] = f,mapping,graph,pairs
    assert len(layouts)==70
    return sorted(layouts.items())


def natural_edges(pairs,m):
    return frozenset(pairs[k] for k in members(m))


def compact(edges):
    return ' '.join(sorted(encode(graph) for graph in edges))


def reorder(groups,mapping):
    if groups=='-':
        return groups
    seq = [groups[j] for j in mapping]
    seen = list(dict.fromkeys(seq))
    return ''.join(str(seen.index(c)) for c in seq)


def test_mirror(table,code,pairs,p,graph,mode,a,w):
    exchange = (0,5,2,4,3,1)
    symmetrical = {transform(exchange,e) for e in graph}==graph
    chosen = ((1,4),(3,5),(3,4))
    for t,z in enumerate(a.series):
        x = a.values(t)
        dx = x[p[4]]-x[p[3]]
        dp = z.p[p[4]]-z.p[p[3]]
        table.check(code,int(symmetrical),mode,t,
                    *(int(e in natural_edges(pairs,z.on)) for e in chosen),
                    *(int(e in natural_edges(pairs,z.flow)) if t<24 else '-' for e in chosen),
                    dx,dp,*(len(a.options(t,p[i])) for i in V))
    if mode=='now':
        sign = {'111001010001111':1,'010111110001110':-1,'011101011001110':0}[code]
        assert a.values(3)[p[4]]-a.values(3)[p[3]]==Q(11*sign,1024)
        assert a.series[4].p[p[4]]-a.series[4].p[p[3]]==Q(sign,32)
        assert bool(a.used&bit(pairs.index((3,4))))==bool(sign)
        if sign==1:
            cand = {1:{'24','024'},4:{'1','13'},3:{'5','45'},5:{'23','24'}}
            for i,expected in cand.items():
                actual = {''.join(sorted(str(j) for edge in natural_edges(pairs,choice)
                                         for j in edge if j!=i)) for choice in a.options(2,p[i])}
                assert actual==expected
            omit = a.f.run(w,p[2],p[2],'O',2,pairs.index((1,4)))
            assert omit.proof()[0]=='moving' and (3,4) not in natural_edges(pairs,omit.last.on)


def design(frames,original):
    layouts = labelled(frames)
    alternatives = Table('variants')
    pairs_table = Table('contrasts')
    clock = Table('mirror')
    counts = Counter()
    history = {}
    cases = []
    totals = defaultdict(Counter)
    for name,w,r,u in original:
        f = frames[name]
        truth = natural_edges(f.pairs,w)
        cases.append((name,word(w),r,encode(f.pairs),truth))
    marked = natural_edges(frames['B'].pairs,int('010111110',2))
    for truth,r in sorted({(g,r) for name,w,r,base,g in cases},key=lambda z:(encode(z[0]),z[1])):
        for code,(f,p,graph,pairs) in layouts:
            if not truth<=graph:
                continue
            m = sum(bit(pairs.index(e)) for e in truth)
            details = []
            results = {}
            for mode,arm in (('smooth','smooth'),('now','F'),('wait','wait')):
                a = f.run(m,p[r],p[r],arm)
                plausible = {natural_edges(pairs,v) for v in a.family()}
                used = natural_edges(pairs,a.used)
                proof,groups = a.proof()
                if mode!='smooth':
                    assert proof!='open'
                results[mode] = plausible,a.whole,used
                counts[mode] += a.whole
                details.extend((compact(plausible),a.whole,encode(natural_edges(pairs,a.last.on)),
                                encode(used),proof,reorder(groups,p)))
                if truth==marked and r==2:
                    test_mirror(clock,code,pairs,p,graph,mode,a,m)
            alternatives.check(encode(truth),r,code,f.kind,*details)
            history[truth,r,code] = results
    for name,w,r,base,g in cases:
        old = history[g,r,base]
        for code,(f,p,graph,pairs) in layouts:
            if not g<=graph:
                continue
            current = history[g,r,code]
            a,b = old['smooth'][0],current['smooth'][0]
            rivals = (a&b)-{g}
            doubts = {edge for edge in g if any(edge not in h for h in rivals)}
            _,u,prev = old['now']
            _,v,next_used = current['now']
            lost = (prev-next_used)&doubts
            gain = (next_used-prev)&doubts
            pairs_table.check(name,w,r,encode(g),base,code,f.kind,int(base==code),int(len(b)==1),
                              len(rivals),int(a==b),encode(doubts),u,v,current['wait'][1],
                              encode(lost),encode(gain))
            groups = ['original'] if base==code else ['different','unique' if len(b)==1 else 'ambiguous']
            if base!=code and rivals:
                groups.append('shared')
            if base!=code and a==b:
                groups.append('exact')
            if code==base:
                assert current['wait'][1]==0
            for group in groups:
                for origin in (name,'AB'):
                    add(totals[origin,group],(1,u and not v,u and v,v and not u,
                        not u and not v,bool(doubts),bool(lost),bool(gain),bool(doubts and not (lost|gain)),
                        bool(lost and gain)))
    assert alternatives.close()==pairs_table.close()==1350
    assert clock.close()==225
    tabulate('switches',totals)
    assert counts=={'smooth':198,'now':342,'wait':198}
    print('scaffolds, mirrors and timed controls',dict(counts),flush=True)


def check():
    frames = {k:Frame(k) for k in 'AB'}
    original = full_grid(frames)
    for f in frames.values():
        f.paths.cache_clear()
    forks(frames,original)
    for f in frames.values():
        f.paths.cache_clear()
    design(frames,original)
    print('rational link-coordinate replay passed',flush=True)


if __name__=='__main__':
    check()
