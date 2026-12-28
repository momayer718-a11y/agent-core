"""Read-only reimplementation. Lists of depths, undirected contacts and arrival events."""
from collections import Counter
import csv
from pathlib import Path
import random
import sys

ROOT = Path(__file__).resolve().parent
N = 12
TOTAL = N*N
V = range(TOTAL)
NEAR = []
for i in V:
    row,col = divmod(i,N)
    NEAR.append([((row+dy)%N)*N + (col+dx)%N for dy,dx in [(0,1),(1,0),(0,-1),(-1,0)]])
PAIRS = [(i,j) for i in V for j in NEAR[i] if i<j]
BLANK = ([0]*TOTAL, frozenset(), frozenset())


def key(a,b):
    return (b,a) if b<a else (a,b)


def word(xs):
    return ' '.join(str(i) for i in xs)


class File:
    def __init__(self,name):
        self.name = name
        with open(ROOT/(name+'.csv'),newline='') as f:
            self.data = list(csv.reader(f))
        self.i = 1

    def take(self,*expected):
        actual = self.data[self.i]
        assert actual == list(map(str,expected)), (self.name,self.i,actual,expected)
        self.i += 1

    def done(self):
        assert self.i==len(self.data)
        print(self.name,self.i-1,'rows checked',flush=True)


def tracks(seed,k,stop):
    rng = random.Random(seed)
    p = rng.sample(range(TOTAL),k)
    positions = [tuple(p)]
    walks = [set()]
    for t in range(stop):
        pairs = set()
        for i,u in enumerate(p):
            v = NEAR[u][rng.randrange(4)]
            p[i] = v
            pairs.add(key(u,v))
        positions.append(tuple(p))
        walks.append(pairs)
    return positions,walks


def verify_wet():
    main,cut = File('wet'),File('cut')
    for seed in range(160000,162048):
        k = 6*(1+(seed-160000)//512)
        pos,walks = tracks(seed,k,42)
        counts = [Counter(p) for p in pos]
        deadlines = [-1]*TOTAL
        tiles = []
        for t,hs in enumerate(counts):
            for u in hs:
                deadlines[u] = t+5
            tiles.append({u for u in V if t<=deadlines[u]})
        assert tiles[36]==set().union(*pos[31:37])
        blocked = set.union(*walks[:37])
        ancient = {}
        for u,v in PAIRS:
            if (u,v) in blocked:
                continue
            times = [t for t in range(37) if u not in tiles[t] or v not in tiles[t]]
            birth = 1+max(times,default=-1)
            if birth>30:
                continue
            death = next((t for t in range(37,43) if u not in tiles[t] or v not in tiles[t]
                          or (u,v) in walks[t]),43)
            ancient[u,v] = birth,death
        # Frozen tiles dry by tick 36. A painted edge must have been traversed.
        assert not (set().union(*walks[31:37])-blocked)
        assert 30+5<36

        def observe(cuts):
            active = {pos[36][0]}
            first = {}
            for j in range(36,43):
                if j>36:
                    previous = active.intersection(tiles[j])
                    active = previous | {v for v in tiles[j]-previous
                        if any(u in previous and cuts.get(key(u,v),(0,0))[1]<=j for u in NEAR[v])}
                for b,s in enumerate(pos[j]):
                    if s in active:
                        first.setdefault(b,j)
            return [first.get(i,-1) for i in range(1,k)]

        def delta(test):
            return (sum(x!=-1 and y==-1 for x,y in zip(ref,test)),
                    sum(x!=-1 and y>x for x,y in zip(ref,test)))

        ref = observe({})
        both = observe(ancient)
        losses = changes = 0
        for (a,b),(start,stop) in ancient.items():
            one = observe({(a,b):(start,stop)})
            l,d = delta(one)
            cut.take(seed,a,b,start,stop,l,d,word(one))
            losses += l>0
            changes += l+d>0
        main.take(seed,k,len(ancient),0,0,sum(t>=0 for t in ref),*delta(both),
                  losses,changes,word(ref),word(both))
    main.done()
    cut.done()


def move(prev,inputs,cap,spread=False,quiet=None,erase=None,omit=None,extra=None):
    old,flame,_ = prev
    q = [0 if h<2 or i in flame else h-1 for i,h in enumerate(old)]
    for x,n in inputs.items():
        q[x] = min(cap,q[x]+n*6)
    if erase is not None:
        q[erase] = 0
    light = {x for x,n in inputs.items() if n>=2 and q[x]}
    for a in flame:
        for b in NEAR[a]:
            if old[b] and b not in flame and q[b] and (a,b)!=quiet:
                light.add(b)
    if extra is not None and q[extra]:
        light.add(extra)
    transfers = set()
    if spread:
        for a,h in enumerate(q):
            if h<1 or h>8 or a in light:
                continue
            for donor in NEAR[a]:
                if q[donor]>=h+4 and donor not in light and (donor,a)!=omit:
                    transfers.add((donor,a))
        for src,dst in transfers:
            q[src]-=1
            q[dst]+=1
    return q,light,transfers


def build(seed,k,cap,spread,stop=96):
    pos,walks = tracks(seed,k,stop)
    land = [Counter(p) for p in pos]
    quiet_age = [0]*TOTAL
    seen = set()
    events = []
    base = []
    for i,data in enumerate(land):
        q,lit,transfer = move(base[-1] if base else BLANK,data,cap,spread)
        base.append((q,lit,transfer))
        if i>90:
            continue
        seen.update(walks[i])
        eligible = []
        for x in lit:
            for y in NEAR[x]:
                if q[y] and y not in lit:
                    ab = key(x,y)
                    if ab not in seen and min(quiet_age[x],quiet_age[y])>=6:
                        eligible.append((ab,x,y))
                    seen.add(ab)
        events.extend((i,x,y) for ab,x,y in sorted(eligible))
        quiet_age = [age+1 if q[u] and u not in lit else 0 for u,age in enumerate(quiet_age)]
    return base,land,events


def variant(base,land,cap,spread,i,end,**kw):
    a = base[:i]
    for j in range(i,end+1):
        a.append(move(a[-1] if a else BLANK,land[j],cap,spread,**(kw if j==i else {})))
    return a


def changed(a,b,t,x,y):
    other = set(V)-{x,y}
    for j in range(t+2,t+7):
        where = (a[j][1]^b[j][1]) & other
        if where:
            hit,cell = j,min(where)
            break
    else:
        hit,cell = 0,-1
    water = next((j for j in range(t+1,t+7) if any(a[j][0][i]!=b[j][0][i] for i in other)),0)
    return hit,cell,water


def same(a,b,start,stop,except_tile=None,water=False):
    for i in range(start,stop+1):
        if a[i][1]!=b[i][1]:
            return False
        if water:
            if any(v!=except_tile and x!=y for v,(x,y) in enumerate(zip(a[i][0],b[i][0]))):
                return False
    return True


def verify_pulse():
    data = File('pulse')
    for seed in range(170000,174096):
        k = (1+(seed-170000)//1024)*6
        for cap in (6,12):
            base,land,found = build(seed,k,cap,False)
            if not found:
                data.take(seed,k,cap,*(['']*17))
                continue
            t,x,y = found[0]
            late = variant(base,land,cap,False,t+1,t+6,quiet=(x,y))
            early = variant(base,land,cap,False,t-6,t+6,erase=y)
            lit,diff,erased = [int(y in state[t+1][1]) for state in (base,late,early)]
            direct = lit-diff
            when,v,w = changed(base,late,t,x,y)
            first = int(same(base,early,t-6,t,y,True))
            last = int(same(late,early,t+1,t+6,y,True))
            strict = int(first and last and direct and not erased and when!=0)
            visits = [land[i][y] for i in range(t-5,t+2)]
            depth = [word(s[i][0][y] for i in range(t-6,t+2)) for s in (base,early)]
            if direct:
                predicted = not any(visits[:-1]) or (visits==[1]+[0]*6 and base[t-6][0][y]>=2)
                assert predicted == (not erased)
            data.take(seed,k,cap,t,x,y,lit,direct,when,v,w,first,last,erased,strict,
                      int(any(visits[:-1])),base[t-6][0][y],word(visits),*depth)
    data.done()


def verify_tide():
    worlds,seams,tests = [File(f) for f in ('tide','edge','exchange')]
    for seed in range(180000,188192):
        k = 6*(1+(seed-180000)//2048)
        base,land,found = build(seed,k,12,True)
        total = Counter()
        for rank,(t,x,y) in enumerate(found[:8],1):
            late = variant(base,land,12,True,t+1,t+6,quiet=(x,y))
            direct = int(y in base[t+1][1] and y not in late[t+1][1])
            when,v,w = changed(base,late,t,x,y)
            total['direct'] += direct
            total['third'] += bool(when)
            drops = good = strict = 0
            for j in range(t-6,t):
                moved = base[j][2]
                if (x,y) not in moved and (y,x) not in moved:
                    continue
                u,z = (x,y) if (x,y) in moved else (y,x)
                alt = variant(base,land,12,True,j,t+6,omit=(u,z))
                assert sum(base[j][0])==sum(alt[j][0])
                off = next((s for s in range(j,t+1) if not alt[s][0][y]),0)
                before = int(same(base,alt,j,t))
                dry = int(not alt[t][0][y])
                after = int(same(late,alt,t+1,t+6))
                ready = int(alt[t+1][0][y]>0)
                early = int(bool(when and direct and before and dry and after))
                rescue = sham = -1
                if early and ready:
                    back = variant(alt,land,12,True,t+1,t+6,extra=y)
                    rescue = int(same(base,back,t+1,t+6))
                    choices = [p for p in moved if set(p).isdisjoint({x,y})]
                    if choices:
                        other = min(choices,key=sorted)
                        ref = variant(base,land,12,True,j,t+6,omit=other)
                        sham = int(same(base,ref,j,t+6))
                passed = int(sham==1 and rescue==1)
                tests.take(seed,rank,j,int(u==x),off,before,dry,after,ready,early,rescue,sham,passed)
                drops+=1
                good+=early
                total['reverse']+=early*(u==y)
                strict+=passed
            seams.take(seed,rank,t,x,y,direct,when,v,w,drops,good,strict)
            total.update(drops=drops,good=good,strict=strict)
        worlds.take(seed,k,len(found),min(8,len(found)),*[total[a] for a in
                    ['direct','third','drops','good','reverse','strict']])
    worlds.done()
    seams.done()
    tests.done()


if __name__=='__main__':
    if not __debug__:
        raise SystemExit('Assertions must be enabled')
    for routine in [verify_wet,verify_pulse,verify_tide]:
        routine()
