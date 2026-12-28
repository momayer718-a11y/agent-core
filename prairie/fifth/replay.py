"""Read-only checks, source-cell traffic and a separate lamp update. Python 3.14."""
from collections import Counter
from functools import cache
from itertools import product
from pathlib import Path
from random import Random
import csv
import json

ROOT = Path(__file__).resolve().parent


def entries(name):
    with (ROOT / (name+'.csv')).open() as f:
        data = csv.reader(f)
        next(data)
        for row in data:
            yield [int(v) if (v.isdigit() or v == '-1') else v for v in row]


class Board:
    def __init__(self, n):
        self.n = n
        self.line = (1 << n)-1
        self.full = (1 << (n*n))-1
        self.west = self.full // self.line
        self.east = self.west << (n-1)
        self.last = (n-1)*n

    def light(self, state, occupied):
        left = (state*2 & self.line) + (state >> (self.n-1))
        right = state//2 + (state%2 << (self.n-1))
        want = ~(left | (~state & right)) & self.line
        return (state & occupied) | (want & ~occupied)

    def cars(self, e, s, gate):
        empty = self.full & ~(e|s|gate)
        right_gap = ((empty & ~self.west) >> 1) + ((empty & self.west) << (self.n-1))
        east_move = e & right_gap
        e = e - east_move + ((east_move & ~self.east)<<1) + ((east_move & self.east)>>(self.n-1))
        empty = self.full & ~(e|s|gate)
        south_move = s & ((empty >> self.n) | ((empty & self.line) << self.last))
        s = s - south_move + ((south_move << self.n) & self.full) + (south_move >> self.last)
        return e, s, east_move.bit_count()+south_move.bit_count()

    def step(self, state, occupants=True, impede=True, override=None):
        e,s,x = state
        y = self.light(x, e|s if occupants else 0)
        gate = (y^x) if impede else 0
        if override is not None:
            gate = (gate & ~override[0]) | override[1]
        a,b,k = self.cars(e,s,gate)
        return (a,b,y), k

    def sample(self, seed, density):
        count = round(self.n*self.n*density/200)
        pts = Random(seed).sample(range(self.n**2),count*2)
        return sum(2**p for p in pts[:count]), sum(2**p for p in pts[count:]), 0


def contact():
    b = Board(16)
    probes = list(entries('probe'))
    data = list(entries('contact'))
    assert len(data) == 5120 and len(probes)==1024
    for i in range(1024):
        seed = 75000+i
        density = 36+6*(i//256)
        initial = b.sample(seed,density)
        mask = (initial[0]|initial[1]) & b.line
        count = (initial[0]+initial[1]).bit_count()
        rested, start, history = {}, {}, []
        for j,arm in enumerate(('apart','cars','lights','both','shift')):
            v = initial
            nflip = moves = 0
            settled = -1
            for t in range(1280):
                if arm=='shift':
                    gate = history[t]
                    e,s,steps = b.cars(*v[:2],gate)
                    v = e,s,0
                else:
                    prior = v[2]
                    v,steps = b.step(v, arm in ('both','cars'), arm in ('both','lights'))
                    gate = prior ^ v[2]
                    if arm=='both':
                        history.append((gate%256)*256 + gate//256)
                    if settled<0 and b.light(v[2],0) == v[2]:
                        settled = t+1
                if t>=1152:
                    moves += steps
                nflip += gate.bit_count()
            rested[arm] = v[2]
            start[arm] = settled
            match = [seed,density,arm,count,settled,moves,nflip,v[2],int(moves>=count*32)]
            if arm == 'shift':
                match[4] = match[7] = ''
            assert data[i*5+j]==match,(seed,arm)
        x = b.light(0,mask)
        for t in range(1,1281):
            y = b.light(x,0)
            if y==x:
                break
            if t!=1280:
                x=y
        else:
            t=-1
        def ok(arm):
            return int(t>0 and start[arm]>0 and x==rested[arm])
        together = int(min(start['cars'],start['both'])>0 and rested['cars']==rested['both'])
        assert probes[i]==[seed,density,mask,t,x,2 if t<0 else 0,ok('cars'),ok('both'),together]
    print('1024 paired maps, 5 arms and first-round probes',flush=True)


def isolated():
    with (ROOT/'isolate.csv').open() as f:
        data=csv.DictReader(f)
        for n in range(3,66):
            for p,c in product(range(2),range(-1,n)):
                r=next(data)
                assert [int(r[x]) for x in ('n','phase','column')]==[n,p,c]
                if c<0:
                    assert (r['settled'],r['period'],r['pattern'])==('-1','2',str(p)*n)
                else:
                    pattern = ''.join(str(((i-c+p)%n)%2) for i in range(n))
                    assert (int(r['settled']),r['period'],r['pattern'])==(n-1-p,'0',pattern)
        assert next(data,None) is None
    print('Single-contact formula and unblocked controls',flush=True)


def train():
    data=list(entries('shift'))
    q=0
    for n in range(5,41):
        b=Board(n)
        for p,c in product(range(2),range(-1,n)):
            schedule=[]
            for arm in ('both','lights','cars','rotated'):
                x=0,b.line<<b.last,p*b.line
                if c>=0:
                    x=0,x[1]-(1<<(b.last+c))+(1<<c),x[2]
                dates=[0 if i==c else -1 for i in range(n)]
                tick=-1
                moves=0
                for t in range(4*n):
                    old=x[2]
                    if arm=='rotated':
                        e,s,k=b.cars(0,x[1],schedule[t])
                        x=e,s,0
                    else:
                        x,k=b.step(x,arm!='lights',arm!='cars')
                        if tick<0 and b.light(x[2],0)==x[2]:
                            tick=t+1
                    if arm=='both':
                        gate=old^x[2]
                        schedule.append((gate*2)% (1<<n) + gate//(1<<(n-1)))
                    if t>=3*n:
                        moves+=k
                    if x[1] & b.line:
                        for i in range(n):
                            if x[1]>>i&1 and dates[i]<0:
                                dates[i]=t+1
                r=data[q]
                q+=1
                if arm=='rotated':
                    assert r[4:6]==['','']
                else:
                    assert r[4:6]==[tick,x[2]],(r[:6],tick,x[2])
                assert r[:4]==[n,p,c,arm] and r[6]==moves and list(map(int,r[8].split()))==dates
                if c<0:
                    assert r[7]==int(arm!='cars')
                elif arm=='both':
                    assert tick==n-1-p and r[7]==1-p and moves==n*n
                    order=[dates[(i+c)%n] for i in range(n)]
                    assert order==[0]+list(range(2,n+1-p))+([2] if p else [])
                elif arm=='rotated':
                    assert r[7]==0
                else:
                    assert r[7]==1
    assert q==len(data)
    print('Paired lane and initial phase trajectories',flush=True)


def deadlines(n,mask):
    ds=[]
    for i in range(n):
        ds.append(next((j for j in range(n) if mask>>((i-j)%n)&1),4*n))
    return [sum(1<<i for i,d in enumerate(ds) if d>=t) for t in range(1,4*n+1)]


def test_mask(b,mask):
    n=b.n
    road=0,mask+((b.line-mask)<<b.last),0
    pending=b.line-mask
    should=pending
    a=z=da=dz=dg=dt=0
    for tick,expected in enumerate(deadlines(n,mask),1):
        v=b.light(a,mask if tick==1 else 0)
        w=b.light(z,mask)
        if a^v!=expected and not da:
            da=tick
        if z^w!=expected and not dz:
            dz=tick
        a,z=v,w
        last=road[2]
        road,_=b.step(road)
        if road[2]^last!=expected and not dg:
            dg=tick
        pending &= ~road[1]
        should &= expected
        if pending!=should and not dt:
            dt=tick
    allowed=all(not (mask>>i&1 and mask>>((i+1)%n)&1) or
                (mask>>((i-2)%n)&1 and not (mask>>((i-1)%n)&1)) for i in range(n))
    return [n,mask,int(allowed),da,dz,dg,dt]


def transfer():
    rows=list(entries('transfer'))
    assert len(rows)==2048
    for ix in range(1024):
        seed=83000+ix
        n=(11,16,23,32)[ix//256]
        b=Board(n)
        rng=Random(seed)
        c=rng.randrange(n)
        start=[0 if i==c else rng.randrange(1,n) for i in range(n)]
        distances=[(n-i)%n for i in start]
        for side in (0,1):
            state=side<<c, sum(1<<(n*r+i) for i,r in enumerate(start) if i!=c)+((1-side)<<c),0
            dates=[-1 if r else 0 for r in start]
            for t,gate in enumerate(deadlines(n,1<<c),1):
                old=state[2]
                state,_=b.step(state)
                assert state[2]^old==gate
                if state[1]&b.line:
                    for i in range(n):
                        if dates[i]==-1 and state[1]>>i&1:
                            dates[i]=t
            assert dates==[0 if i==c else max(d,(i-c)%n+1+side) for i,d in enumerate(distances)]
            assert rows[2*ix+side]==[seed,n,c,side,0,0,' '.join(map(str,distances)),' '.join(map(str,dates))]
    i=0
    samples=list(entries('screen'))
    for n in range(5,16):
        b=Board(n)
        for m in range(1<<n):
            assert samples[i]==test_mask(b,m),(n,m)
            i+=1
    assert i==len(samples)==65504
    print('Irregular arrivals, all initial lane words',flush=True)
    rows=list(entries('counter'))
    assert len(rows)==2048
    for ix,record in enumerate(rows):
        n=(15,16,23,24)[ix//512]
        density=(36,42,48,54)[ix//128%4]
        seed=85000+ix
        b=Board(n)
        actual=one=b.sample(seed,density)
        copy=actual[:2]
        mask=(actual[0]|actual[1])&b.line
        dg=dv=do=0
        for t,g in enumerate(deadlines(n,mask),1):
            prior=actual[2]
            prev=one[2]
            actual,_=b.step(actual)
            one,_=b.step(one,True,False)
            copy=b.cars(*copy,g)[:2]
            if actual[2]^prior!=g and not dg:
                dg=t
            if copy!=actual[:2] and not dv:
                dv=t
            if one[2]^prev!=g and not do:
                do=t
        word=f'{mask:0{n}b}'[::-1]*2
        ok=int('111' not in word and '0011' not in word)
        assert record==[seed,n,density,mask,ok,dg,dv,do],seed
    print('Mixed traffic against the distance formula',flush=True)


def groups(n, flags):
    on = {i for i in range(n) if flags>>i&1}
    out = []
    for j in sorted(on):
        if (j-1)%n in on:
            continue
        interval = [j]
        while (interval[-1]+1)%n in on:
            interval.append((interval[-1]+1)%n)
        out.append(interval)
    return out


def adversarial():
    rows=list(entries('witness'))
    cursor=0
    for n in range(3,7):
        b=Board(n)
        # Enumerate occupancies rather than choices of flip subsets.
        @cache
        def post(on, last, locked):
            result = set()
            for occ in range(1<<n):
                if locked and occ&last:
                    continue
                new = b.light(on,occ)
                result.add((new,new^on))
            return result

        @cache
        def universal(on, last, arc, locked):
            wave={(on,last)}
            seen=set()
            tick=1
            while wave:
                future=set().union(*(post(x,y,locked) for x,y in wave))
                for x,y in future:
                    for j,pos in enumerate(arc):
                        if (y>>pos)&1 != int(j>=tick):
                            return False
                if tick>=len(arc):
                    seen |= wave
                    future -= seen
                wave=future
                tick+=1
            return True

        for on,occ in product(range(1<<n),repeat=2):
            new=b.light(on,occ)
            intervals=groups(n,new & ~on)
            misses=[sum(not universal(new,on^new,tuple(arc),lock) for arc in intervals)
                    for lock in (1,0)]
            assert rows[cursor]==[n,on,occ,len(intervals),*misses]
            cursor+=1
    assert cursor==len(rows)==5440
    print('All small-ring occupancy continuations',flush=True)


def natural():
    data=json.loads((ROOT/'witness.json').read_text())['records']
    assert len(data)==16384
    result=Counter()
    for i,r in enumerate(data):
        seed=91000+i
        n=(17,23,29,35)[i//4096]
        density=(30,36,42,48)[i//1024%4]
        b=Board(n)
        rng=Random(500000+seed)
        live=(*b.sample(seed,density)[:2],sum(rng.randrange(2)*2**j for j in range(n)))
        assert r[:3]==[seed,n,density]
        window=None
        a=z=bad=0
        for t in range(1,4*n+1):
            old=live[2]
            live,_=b.step(live)
            if window is None:
                if 1<t<=2*n:
                    for window0 in groups(n,live[2]&~old):
                        if len(window0)>=3:
                            window=window0
                            start=t
                            forward=reverse=live
                            positions=sum(2**j for j in window)
                            break
                continue
            k=t-start
            early=sum(2**j for j in window[k:])
            late=sum(2**j for j in window[::-1][k:])
            if ((live[2]^old)&positions)!=early and not bad:
                bad=t
            forward,_=b.step(forward,override=(positions,early))
            reverse,_=b.step(reverse,override=(positions,late))
            if forward[:2]!=live[:2] and not a:
                a=t
            if reverse[:2]!=live[:2] and not z:
                z=t
        if window is None:
            assert r[3:]==['']*7
        else:
            end=int(live[:2]!=reverse[:2])
            assert r[3:]==[start,window[0],len(window),bad,a,z,end],seed
            result[(a>0,z>0,end)]+=1
    print('Natural starts',result)
    assert result == {(False,True,1):1548,(False,True,0):191,(False,False,0):266}


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Run with Python assertions enabled')
    contact()
    isolated()
    train()
    transfer()
    adversarial()
    natural()
