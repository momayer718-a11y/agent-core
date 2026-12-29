"""Independent audit of the conditional cohort. Only reads published tables."""
from collections import Counter,defaultdict
from itertools import permutations,product
from math import lcm
from audit import EDGE,WATER,Test,parse,score,connected,dec,fmt,compare,mask

ORDERS = [''.join(z) for z in permutations(EDGE) if EDGE.index(z[0])<EDGE.index(z[-1])]


def fields(r,cols):
    return tuple(r[k] for k in cols.split())


def records(r,cols):
    return tuple(map(int,fields(r,cols)))


def roll_at(seq,k,i):
    if i>=len(seq):
        i = k+(i-k)%(len(seq)-k)
    return seq[i]


def signal(seq,i):
    return 'w' if all(s[i] for s in seq) else 'm' if any(s[i] for s in seq) else 'd'


class World(Test):
    def __init__(self,e,old=None):
        super().__init__(dict(e,order=ORDERS[int(e['chain'])]))
        self.allowed = old
        self.next = {}
        self.absent = {}
        self.tail = {}
        self.routes = {}

    def pick(self,h):
        if h not in self.routes:
            if self.allowed is None:
                self.routes[h] = super().pick(h)
            else:
                cost = [(v,k) for k,v in self.prices(h).items() if k in self.allowed]
                self.routes[h] = min(cost)[1] if cost else '-'
        return self.routes[h]

    def good(self,h):
        if h not in self.next:
            self.next[h] = self.flow(h,self.pick(h))
        return self.next[h]

    def dry(self,h):
        if h not in self.absent:
            self.absent[h] = super().dry(h)
        return self.absent[h]

    def walk(self,h):
        trail = {}
        while h not in trail:
            trail[h] = len(trail)
            h = self.good(h)
        return list(trail),trail[h]

    def hit(self,h):
        if h not in self.tail:
            z = self.dry(h)
            y = self.good(h)
            seq,k = self.walk(z)
            self.tail[h] = seq,k,score([connected(t) for t in seq],k),tuple(a-b for a,b in zip(y,z))
        return self.tail[h]

    def anywhere(self,h,allowed):
        stack,seen = [h],set()
        while stack:
            s = stack.pop()
            if s not in seen:
                if connected(s):
                    return True
                seen.add(s)
                for m in self.prices(s):
                    if m in allowed:
                        stack.append(self.flow(s,m))
        return False

    def universal(self,start,gap,test,old=None):
        # For each previously unseen pre-shock state, collect every possible waiting endpoint.
        to_do = set(start)
        done = set()
        while to_do:
            h = to_do.pop()
            if h in done:
                continue
            done.add(h)
            seq,k,x,_ = self.hit(h)
            if (x[1] if test=='S' else not x[3]):
                return False
            if old is not None and any(self.pick(z) not in old|{'-'} for z in seq):
                return False
            to_do.update(set(seq[min(k,gap):])-done)
        return True

    def certify(self,start,gap,test,witness=None):
        # Verify an upper bound by closure and a lower bound by a path, without widest paths.
        g = float('inf') if gap=='inf' else int(gap)
        if g<float('inf'):
            assert g>=1 and self.universal(start,g,test)
        if not witness:
            assert not self.universal(start,g-1,test)
            return
        bits = witness.split(',')
        pos = start.index(min(start))
        i = int(bits[0])
        assert 0<=i<len(start)
        h = start[(pos+i)%len(start)]
        shortest = float('inf')
        for token in bits[1:]:
            seq,k,_,_ = self.hit(h)
            days = int(token.rstrip('*'))
            assert 0<=days<len(seq)
            assert token.endswith('*')==(days>=k)
            if days<k:
                shortest = min(shortest,days)
            h = seq[days]
        assert shortest+1==g
        x = self.hit(h)[2]
        assert x[1] if test=='S' else not x[3]

    def restored(self,z,dates,key,gap):
        seq,k = self.walk(z)
        values = [connected(t) for t in seq]
        result = score(values,k)
        assert tuple(dates)==(next((j for j,s in enumerate(values,1) if s),0),result[3])
        assert fmt(min(seq[k:]))==key
        if result[3]:
            self.certify(seq[k:],gap,'S')
        else:
            assert gap=='-'


def reconstruct(a,e):
    pre,p,k = a.replay((3*a.H,)*6,True)
    seq,steps,mu = a.replay(pre[k+a.cut])
    U0 = seq[mu:]
    assert all(h[4] for h in seq)
    test = set(steps.split('|')[1])
    assert test & set('PQ') and test & set('LRI')
    lo,hi = min(z[4] for z in U0),max(z[4] for z in U0)
    assert any((a.pick(h[:4]+(lo,h[5])) in 'PQ' and a.pick(h[:4]+(hi,h[5])) in 'LRI')
               for h in U0)
    h = U0[a.phase]
    assert fmt(h)==e['before']
    post,k,x,_ = a.hit(h)
    assert x[1]==1 and (x[2],x[3])==records(e,'first stable') and x[3]>0
    U = U0[a.phase+1:]+U0[:a.phase+1]
    W = post[k:]
    assert all(connected(t) for t in W+U)
    old = set((p+steps).replace('|',''))-{'-'}
    fresh = {a.pick(t) for t in post[:x[2]-1]}-old-{'-'}
    z = post[0]
    menu = set(a.prices(z))
    only = old & menu
    joint = False
    if fresh and only and not a.anywhere(z,old):
        joint = not any(a.anywhere(tuple(g if j in WATER[m] else 0 for j,g in zip(EDGE,z)),WATER)
                        for m in only)
    assert (joint,joint and menu=={'I'})==records(e,'joint main')
    return h,post,k,W,U,old,fresh


def clocks(a,W,U,k,f,p):
    ww,uu = [[a.hit(h)[2] for h in arm] for arm in [W,U]]
    assert (''.join(x[0] for x in ww),''.join(x[0] for x in uu))==fields(p,'W U')
    assert (all(not x[1] for x in ww),all(not y[1] for y in uu),
            all(x[3] for x in ww),all(y[3] for y in uu))==records(p,'hold_W hold_U restore_W restore_U')
    c = Counter()
    w,u = W[0],U[k%len(U)]
    anchors = set()
    while (w,u) not in anchors:
        anchors.add((w,u))
        _,_,x,d = a.hit(w)
        _,_,y,b = a.hit(u)
        c['days'] += 1
        kind = {'+':'win','-':'lose','=':'tie','?':'mixed'}[compare(x,y)]
        c[kind] += 1
        if d==b:
            c['equal_delta'] += 1
            c['dx_'+kind] += 1
        if x[1]==y[1]==1:
            c['both_broke'] += 1
            if x[3] and y[3]:
                tag = 'faster' if x[3]<y[3] else 'slower' if x[3]>y[3] else 'same'
                c['both_stable'] += 1
                c[tag] += 1
                if d==b:
                    c['dx_both'] += 1
                    c['dx_'+tag] += 1
        w,u = a.good(w),a.good(u)
    assert c['days']==lcm(len(W),len(U))
    assert all(int(f[t])==c[t] for t in f if t!='id')


def check_row(a,e,d,f,p,q):
    h,post,k,W,U,old,fresh = reconstruct(a,e)
    assert records(d,'w_size u_size dawn')==(len(W),len(U),k+1)
    assert fields(d,'w_key u_key')==(fmt(min(W)),fmt(min(U)))
    assert fields(d,'x e x_before')==(signal(W,4),signal(W,5),signal(post,4))
    assert d['fresh']==(''.join(j for j in WATER if j in fresh) or '-')
    assert set(d['routes'])=={a.pick(s) for s in W}-{'-'}
    entry = U[k%len(U):]+U[:k%len(U)]
    if W[0] in entry:
        j = entry.index(W[0])
        assert W==entry[j:]+entry[:j] and int(d['shift'])==j
        assert d['kind']==('equal' if j==0 else 'shift')
    else:
        assert d['kind']=='new' and not set(W)&set(U)
    clocks(a,W,U,k,f,p)
    for label,start in [('sW',W),('rW',W),('rU',U)]:
        a.certify(start,p[label],label[0].upper(),q[label])
    return h,post,k,W,U,old,fresh


def check_grid():
    slots = [i for i,c in enumerate(ORDERS) if ('e' in c[::5] and c[c.index('e')//5*3+1]!='x')]
    assert len(slots)==96
    totals = Counter()
    cells = {}
    grid = parse('grid.tsv')
    for h,q,index,s,w in product(range(2,6),range(3,7),slots,EDGE,(1,2)):
        r = next(grid)
        assert records(r,'H q chain wear')==(h,q,index,w) and r['slow']==s
        key = tuple(list(r.values())[:5])
        assert key not in cells and r['bases']=='468'
        cells[key] = int(r['hard'])
        c = {k:int(v) for k,v in list(r.items())[5:]}
        assert c['missed']==c['held']+c['delayed']+c['loss']
        assert c['loss']==c['gone']+c['flicker']+c['hard']
        totals.update(c)
    assert next(grid,None) is None
    assert tuple(totals[k] for k in 'bases missed loss hard'.split())==(8626176,17735395,258943,48555)
    return cells


def check_bulk(full=False,progress=None):
    cells = check_grid()
    targets = {int(r['id']) for r in parse('matches.tsv')}
    targets |= {int(r['id']) for r in parse('examples.tsv')}
    targets |= {1866,2865,4376,19538,20201,21683,47891,48506}
    seen = set()
    devices,initial,loops = {},{},{}
    checked = 0
    groups = Counter()
    source = [parse(n+'.tsv') for n in ('lineage','circuits','calendar','repeat','bounds')]
    for i,(e,d,f,p,q) in enumerate(zip(*source,strict=True),1):
        spec = tuple(e.values())[:8]
        entry = spec+fields(e,'cut phase')
        assert entry not in seen
        seen.add(entry)
        cells[spec[:5]] -= 1
        key = spec+(e['before'],)
        pair = spec+fields(d,'w_key u_key')
        assert records(d,'device initial loops')==(
            devices.setdefault(spec,i),initial.setdefault(key,i),loops.setdefault(pair,i))
        assert all(int(z['id'])==i for z in [d,f,p,q])
        s,w,u = (float(x) for x in fields(p,'sW rW rU'))
        assert w<=s and w<=u and int(p['hold_U'])==0
        groups['hold'] += int(p['hold_W'])
        groups['strong'] += s<float('inf')
        groups['joint'] += int(e['joint'])
        groups['main'] += int(e['main'])
        if full or i in targets or e['joint']=='1' or i%101==1:
            check_row(World(e),e,d,f,p,q)
            checked += 1
        if progress and i%10000==0:
            progress(i,checked)
    assert all(n==0 for n in cells.values())
    assert (len(seen),len(devices),len(initial),len(loops))==(48555,18817,22372,19620)
    assert groups==dict(hold=5046,strong=4890,joint=718,main=24)
    return checked
