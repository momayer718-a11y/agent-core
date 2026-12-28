"""Run with python3.14 -B verify.py. No network, process launch, or file writes."""
import csv
import sys
from collections import Counter
from fractions import Fraction
from functools import lru_cache
from itertools import product
from pathlib import Path

import belts
import relay
import gaps

if not __debug__:
    raise RuntimeError("verification requires assertions")

def data(name):
    with Path(name+'.csv').open() as f:
        yield from csv.DictReader(f)

def repeat():
    outputs = set()
    totals = [0,0,0]
    for make,key in ((belts.first,'first'),(relay.second,'second'),(gaps.third,'third')):
        for file,body in make().items():
            assert file not in outputs and Path(file).read_bytes()==body.encode(), file
            outputs.add(file)
        for r in data(key+'_cost'):
            totals[0] += int(r['worlds'])
            totals[1] += int(r['steps'])
            totals[2] += int(r.get('computed',r['steps']))
            assert int(r['max']) <= 10000
        print(key, 'reconstructed', flush=True)
    assert {p.name for p in Path('.').glob('*.csv')} == outputs
    assert totals == [1912634,87815382,13681703]
    assert totals[1] < 100_000_000
    print(len(outputs),'tables exact. Worlds, orbit lengths, computed steps:',*totals,flush=True)

# A second implementation. Move individual beads, then reuse whole solved tails.
# No rotation masks, table constructors or simulator transitions from the study.
def occupied(n,a):
    return {p for p in range(n) if a >> p & 1}

@lru_cache(None)
def masks(n,gap):
    def extend(word):
        if len(word)==n:
            if '1' in word and all('1'+'0'*i+'1' not in word*2 for i in range(gap-1)):
                yield int(word,2)
            return
        yield from extend(word+'0')
        if '1' not in word[-(gap-1):]:
            yield from extend(word+'1')
    return tuple(extend(''))

@lru_cache(65536)
def lane(n,a,brake=None):
    pos = occupied(n,a)
    go = {i for i in pos if (i+1)%n not in pos and i!=brake}
    def move(free):
        return sum(1 << ((p+int(p in free))%n) for p in pos)
    return (move(go),move(go-{0}),0 in go,1 in pos)

def contact(n,a,s):
    return all((a >> ((-s-i)%n)) & 1 for i in range(3))

def graph(n,m,tail,mode,s,aa,bb):
    # Index results by initial masks. A cycle's totals apply from every phase.
    done = {}
    window = tuple(1 << ((-s-i)%n) for i in range(3))
    for a0,b0 in product(aa,bb):
        if len(done)>180000:
            done.clear()
        point = a0,b0
        seen = {}
        path = []
        while point not in done and point not in seen:
            a,b = point
            seen[point] = len(path)
            free,stop,A,_ = lane(n,a)
            run,wait,B,tail_here = lane(m,b)
            full = bool(window[0]&a and window[1]&a and window[2]&a)
            win = A and B and (mode=='all' or (mode=='bar' and full))
            through = A and (win or (not B and not (tail and tail_here)))
            path.append((point,through,B and not win,win,full))
            point = (free if through else stop, wait if win else run)
        if point in done:
            h = len(path)
            result = done[point]
        else:
            h = seen[point]
            cycle = path[h:]
            result = (sum(z[1] for z in cycle),sum(z[2] for z in cycle),len(cycle),
                      sum(z[3] for z in cycle),0,any(z[4] for z in cycle))
            for z in cycle:
                done[z[0]] = result
        for j in range(h-1,-1,-1):
            pt,_,_,win,full = path[j]
            x,y,t,rep,pre,ever = result
            result = x,y,t,rep,pre+win,ever or full
            done[pt] = result
        yield a0,b0,result

def cmp(p,q):
    x,y,t = p[:3]
    u,v,r = q[:3]
    def sg(a,b):
        return int(a>b)-int(a<b)
    return sg(x*r,u*t),sg(y*r,v*t),sg((x+y)*r,(u+v)*t)

def matches(name, counts, skip=()):
    res = Counter()
    for row in data(name):
        key = tuple(int(x) if x.lstrip('-').isdigit() else x
                    for k,x in row.items() if k!='count' and k not in skip)
        res[key] += int(row['count'])
    assert counts==res, (name,counts-res,res-counts)

def small():
    density,offsets,turn,priority = (Counter() for _ in range(4))
    for tail in (0,1):
        def study(s,mode):
            return graph(12,12,tail,mode,s,masks(12,2),masks(12,3))
        ref = {(a,b):p for a,b,p in study(0,'off')}
        for s in range(10):
            for a,b,p in study(s,'bar'):
                d = cmp(p,ref[a,b])
                kind = ('repeat' if p[3] else 'once_or_finite' if p[4] else
                        'miss' if p[5] else 'empty')
                offsets[tail,s,kind,*d] += 1
                density[tail,s,a.bit_count(),b.bit_count(),kind,*d] += 1
    matches('offsets',offsets,('relay',))
    matches('density',density)
    events = {(int(z['m']),int(z['a']),int(z['b'])):z for z in data('cuts')}
    for m in range(6,14):
        def study(mode):
            return graph(14,m,True,mode,4,masks(14,2),masks(m,3))
        off = {(a,b):p for a,b,p in study('off')}
        allwin = {(a,b):p for a,b,p in study('all')}
        for a,b,p in study('bar'):
            used = bool(p[3]+p[4])
            turn[m,p[4],p[3],*cmp(p,off[a,b])] += 1
            priority[m,int(used),*cmp(allwin[a,b],off[a,b]),*cmp(p,allwin[a,b])] += 1
            if used:
                z = events.pop((m,a,b))
                assert p[:4]==tuple(int(z[k]) for k in ('A','B','T','fire'))
                assert a.bit_count()==7 and a in (5461,10922)
                check_cut(a,b,m,z)
    assert not events and not list(data('alias'))
    matches('turn',turn)
    matches('priority',priority)
    print('Independent traffic graphs and interruptions agree',flush=True)

# Explicit interventions, active gate history, paired transplants.
def walk(n,m,a,b,mode,cut=-1):
    first = {}
    rows = []
    last_loss = -100
    while True:
        t = len(rows)
        if t>cut and (mode!='once' or t>6):
            state = a,b,min(7,t-last_loss)
            if state in first:
                return rows,first[state]
            first[state]=t
        assert t<10000
        a1,a0,A,_ = lane(n,a,n-2 if t==cut else None)
        b1,b0,B,occ = lane(m,b)
        ask = A and B
        yes = ask and ((mode=='bar' and contact(n,a,4))
                       or (mode=='timer' and t-last_loss==6)
                       or (mode=='once' and t==6))
        x = A and not occ and (not B or yes)
        y = B and not yes
        if mode=='timer' and y:
            last_loss = t if ask else -100
        rows.append((a,b,x,y,yes))
        a,b = (a1 if x else a0),(b1 if y else b0)

def at(run,t):
    r,h = run
    return r[t] if t<len(r) else r[h+(t-h)%(len(r)-h)]

def count(run):
    r,h = run
    c = r[h:]
    return sum(x[2] for x in c),sum(x[3] for x in c),len(c),sum(x[4] for x in c)

def check_cut(a,b,m,z):
    t = int(z['t'])
    run = walk(14,m,a,b,'bar')
    cut = walk(14,m,a,b,'bar',t-6)
    assert next(k for k,r in enumerate(run[0]) if r[4])==t>=6
    assert all(at(run,k)[0]%4==at(cut,k)[0]%4 and at(run,k)[1]==at(cut,k)[1]
               for k in range(t+1))
    assert all(at(run,k)[2:]==at(cut,k)[2:] for k in range(t))
    assert all(contact(14,at(run,t-4+j)[0],j) for j in range(5))
    assert set(z['old'].split('.')).isdisjoint(z['new'].split('.'))
    assert not at(cut,t)[4]
    assert count(cut)==tuple(int(z[k]) for k in ('cutA','cutB','cutT','cut_fire'))
    assert int(any(r[4] for r in cut[0]))==int(z['cut_ever'])

def rates(x):
    a,b,t = x[:3]
    return Fraction(a,t),Fraction(b,t)

def different(left,right):
    # Test equality until the ordered pair of orbit indices repeats.
    def index(path,t):
        rows,h = path
        return t if t<len(rows) else h+(t-h)%(len(rows)-h)
    t = 0
    seen = set()
    while True:
        state = index(left,t),index(right,t)
        if state in seen:
            return -1
        seen.add(state)
        if at(left,t)[4]!=at(right,t)[4]:
            return t
        t += 1

@lru_cache(None)
def passages(n,k,m,b,shift):
    # Derive a scalar event calendar without creating any conveyor cells.
    times = {(-j)%m for j in occupied(m,b)}
    if shift:
        times.remove(6%m)
        times.add(7%m)
    blocked = times | {(u+1)%m for u in times}
    fired = []
    seen = {}
    for i in range(10000):
        now = max(fired[-1]+2 if i else 0,fired[-k]+n if i>=k else 2*i)
        while now%m in blocked:
            now += 1
        fired.append(now)
        if len(fired)>=k:
            key = now%m,tuple(v-now for v in fired[-k:])
            if key in seen:
                j = seen[key]
                return Fraction(i-j,now-fired[j]),Fraction(len(times),m)
            seen[key]=i
    raise AssertionError('calendar did not close')

def pressure():
    groups = {}
    counts = Counter()
    schedules = set()
    for row in data('swap'):
        n,m,a,b = (int(row[k]) for k in ('n','m','a','b'))
        k = a.bit_count()
        schedules.add((m,b))
        path = [walk(n,m,a,b,w) for w in ('off','bar','once','timer')]
        off,bar,once,clock = path
        assert (at(off,6)[0]%4,at(off,6)[1]%4)==(1,1)
        assert different(bar,clock)==int(row['diff'])
        assert int(at(bar,6)[4])==int(row['at6'])
        x,y = at(off,9)[:2]
        u,v = at(once,9)[:2]
        path.extend((walk(n,m,x,v,'off'),walk(n,m,u,y,'off')))
        p,q,r,c,t,g = [count(z) for z in path]
        assert q[3]==int(row['rep']) and c[3]==int(row['clock_rep'])
        assert sum(z[4] for z in bar[0][:bar[1]])==int(row['pre'])
        for key,tr in zip(('off','bar','once','clock','take','give'),path):
            assert rates(count(tr))==rates(tuple(map(int,row[key].split('.'))))
        assert rates(p)==rates(g)==passages(n,k,m,b,False)
        assert rates(r)==rates(t)==passages(n,k,m,b,True)
        if n==2*k:
            arr = sorted((-j)%m for j in occupied(m,b))
            orig = sum((j-i-1)//2 for i,j in zip(arr,arr[1:]+[m]))
            extra = int(len(arr)>1 and ((arr+[m])[2]-6)%2==0)
            assert rates(p)[0]*m==orig and rates(r)[0]*m==orig+extra
        obs = tuple((at(bar,j)[0]%4,at(bar,j)[1],at(bar,j)[2:4] if j<6 else ()) for j in range(7))
        hist,hits = groups.setdefault((n,m,b,k),(obs,set()))
        assert hist==obs
        hits.add(row['at6'])
        counts[cmp(q,p)] += 1
    assert len(schedules)==47 and len(groups)==1363
    assert sum(len(y)==2 for x,y in groups.values())==282
    assert counts=={(0,0,0):25704,(1,0,1):374,(1,-1,1):6,(-1,0,-1):1}
    print('All transfers and both event calendars agree.',dict(counts),flush=True)

if __name__=='__main__':
    if not sys.dont_write_bytecode:
        raise SystemExit('please use python3.14 -B verify.py')
    repeat()
    small()
    pressure()
    print('OK')
