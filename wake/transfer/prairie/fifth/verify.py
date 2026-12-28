"""Independent, offline, read-only audit. No imports from the generators."""
import csv
from collections import Counter
from fractions import Fraction as F
from functools import lru_cache
from itertools import permutations, combinations, accumulate, chain
from math import comb
from pathlib import Path
from time import process_time

ROOT = Path(__file__).resolve().parent
LEVELS = (24, 25, 26, 74, 75, 76)
HALF = F(1, 2)
RIGS = dict(step=(1,0,1), mass=(F(5,4),0,1), ramp=(1,HALF,1),
            loaded=(F(5,4),HALF,1), wait=(F(5,4),HALF,6))


def table(name, header):
    with (ROOT/(name+'.csv')).open(newline='') as src:
        rows = csv.reader(src)
        assert next(rows) == header
        yield from rows


@lru_cache(maxsize=65536)
def move(p, b, travel, ramp, wait):
    """Lab momentum variable p=(1+m)u. Intersect its reachable cone with
    the moving target V. Integrate the two lab paths separately to contact."""
    d = abs(travel)
    speed = F(1 if travel > 0 else -1)
    phases = [(speed, speed, F(d)-ramp)]
    if ramp:
        phases = [(0, speed, ramp)] + phases + [(speed, 0, ramp)]
    phases.append((0, 0, F(wait)))
    increments = []
    for left, right, time in phases:
        radius = b*time
        end = min(p+radius, max(p-radius, right))
        path = [(F(0), p, left)]
        if (p < left and p+radius > right) or (p > left and p-radius < right):
            side = 1 if p < left else -1
            portion = (left-p)/(side*radius-(right-left))
            match = left+portion*(right-left)
            path.append((time*portion, match, match))
            budget = (1-portion)*radius
            end = min(match+budget, max(match-budget, right))
        path.append((time, end, right))
        for (a, u, v), (c, y, z) in zip(path, path[1:]):
            body = (v+z)*(c-a)/2
            cargo = (u+y)*(c-a)/2
            assert (u-v)*(y-z) >= 0 and abs(y-u) <= b*(c-a)
            if body != cargo:
                increments.append(cargo-body)
        p = end
    return p, tuple(increments)


def cycle(order, rig, level):
    scale, ramp, wait = rig
    b = scale*F(level,100)
    pos = p = 0
    pieces = []
    for dest in (*order, 0):
        p, ds = move(p, b, pos-dest, ramp, wait if dest else 6)
        pieces.extend(ds)
        pos = dest
    assert p == 0
    return pieces


def checkpoints(pieces):
    x = length = 0
    stops = [(x, length)]
    for dx in pieces:
        x += dx
        length += abs(dx)
        stops.append((x, length))
    low = min(stops)[0]
    high = max(stops)[0]
    for i in range(24):
        offset = i*x
        if offset+low > -6 and offset+high < 6:
            continue
        for y, slide in stops:
            if abs(y+offset) >= 6:
                side = 1 if y+offset > 0 else -1
                return x, low, high, length, side*(i+1), i*length+slide-abs(y+offset)+6
    return x, low, high, length, 0, 24*length


def first():
    fields = 'slow fast work_s work_f margin ok'.split()
    header = 'order travel extra reverse_ok'.split()+[
        stem+key for stem in ('','off_','outback_') for key in fields]

    def score(order):
        a, _, _, s, *_ = checkpoints(cycle(order,RIGS['step'],25))
        b, _, _, t, *_ = checkpoints(cycle(order,RIGS['step'],75))
        margin = max(0, min(a,-b), min(-a,b))
        return a,b,s/4 if s else 0,3*t/4 if t else 0,margin,int(margin>=F(1,4))

    scores = {p:score(p) for p in permutations(range(1,7))}
    for (p, val), row in zip(scores.items(),table('light',header),strict=True):
        d = sum(abs(i-j) for i,j in zip((0,)+p,p+(0,)))
        # Both half strokes begin at rest and are mirror partners.
        control = []
        for level in (25,75):
            total = []
            for direction in (-1,1):
                state, path = move(0,F(level,100),direction*(d//2),0,6)
                assert not state
                total.extend(path)
            assert not sum(total)
            control.append(sum(map(abs,total))*F(level,100))
        expected = [''.join(map(str,p)), d, d-12, scores[p[::-1]][5],
                    *val, *([0]*6), 0, 0, *control, 0, 0]
        assert row == list(map(str,expected)), p
    assert sum(v[5] for v in scores.values()) == 136
    assert sum(v[4]>0 for v in scores.values()) == 164
    print('Light-load routes and controls verified',len(scores),flush=True)


def outlets():
    header = ['holes','ranks']+[p+'_'+k for p in 'sf'
        for k in 'net min max slip exit used'.split()]
    ranks = set()
    for count in range(7):
        for out in combinations(range(1,7),count):
            path = out+(7,)+tuple(i for i in range(6,0,-1) if i not in out)
            ranks.add(''.join(map(str,path)))
    keys = {('-'.join(map(str,h)),s) for h in combinations(range(1,11),7) for s in ranks}
    assert len(keys)==7680
    for name, rig in RIGS.items():
        remaining = keys.copy()
        count = Counter()
        max_reach = 0
        for h, s, *values in table(name,header):
            remaining.remove((h,s))
            loc = list(map(int,h.split('-')))
            order = tuple(loc[int(i)-1] for i in s)
            a, b = [checkpoints(cycle(order,rig,l)) for l in (25,75)]
            assert values == list(map(str,(*a,*b))), (name,h,s,a,b)
            count['ok' if a[4]>0>b[4] else 'wrong' if a[4]<0 or b[4]>0 else 'late'] += 1
            if name=='loaded':
                k = sum(j-i for i,j in zip((0,)+order,order+(0,)) if abs(i-j)==1)
                assert b[0]==F(49*k,2209) and b[4]==0
                max_reach = max(max_reach, b[2]+max(0,23*b[0]), -b[1]-min(0,23*b[0]))
        assert not remaining
        if name=='loaded':
            assert max_reach==F(35223,8836)
        print(name,dict(count),flush=True)


def split(word):
    return tuple(int(i) for i in word.split('.'))


def order_for(word,gaps):
    assert len(gaps)==len(word)+1 and min(gaps)>=6
    steps = [gaps[-1]]
    for n,d in reversed(list(zip(word,gaps[:-1],strict=True))):
        steps.extend([1]*n + [d])
    return tuple(reversed(list(accumulate(steps))))


def summary(ds):
    points = list(accumulate(ds,initial=0))
    return points[-1], min(points), max(points)


@lru_cache(None)
def parts(level):
    b = F(level,80)
    sign = 1 if level<50 else -1
    def motion(p,d,wait=1):
        q, ds = move(p,b,d,HALF,wait)
        return q, tuple(sign*x for x in ds)
    initial, start = motion(0,-6)
    reset, turn = motion(initial,6)
    assert reset==max(0,1-3*b/2) and initial==-reset
    chunks = []
    for j in range(17):
        cur, unit = reset, ()
        for _ in range(j):
            cur, path = motion(cur,1)
            unit += path
        q, ds = motion(cur,6)
        assert q==reset
        assert motion(cur,17)==(q,ds)
        z, final = motion(cur,6,6)
        assert z==0
        chunks.append((unit+ds, unit+final))
    return start+turn, chunks


@lru_cache(None)
def suffix(level,cap,n,r):
    """Solve from the other end, absorbing the last dwell into the last block."""
    _, chunks = parts(level)
    candidates = []
    for j in range(max(0,n-cap*(r-1)), min(cap,n)+1):
        x, low, _ = summary(chunks[j][r==1])
        if r>1:
            d, m = suffix(level,cap,n-j,r-1)
            candidates.append((x+d,min(low,x+m)))
        else:
            candidates.append((x,low))
    return tuple(map(min,zip(*candidates)))


def cardinality(n,r,cap):
    return sum((-1)**i * comb(r,i)*comb(n-i*(cap+1)+r-1,r-1)
               for i in range(min(r,n//(cap+1))+1))


def proofs():
    header = 'level cap n r count min_net min_low crest reach_bound status example exit net_word low_word'.split()
    keys = {(l,c,n,r) for l in LEVELS for c in (2,16) for n in range(10,17)
            for r in range(1,19) if n<=c*r}
    outcomes = {}
    for row in table('bounds',header):
        l,c,n,r,count = map(int,row[:5])
        keys.remove((l,c,n,r))
        assert count==cardinality(n,r,c)
        net,low,extra,bound = map(F,row[5:9])
        status,example,event,netword,lowword = row[9:]
        start, chunks = parts(l)
        d, floor, _ = summary(start)
        x, m = suffix(l,c,n,r)
        assert net==d+x and low==min(floor,d+m)
        crest = min(max(accumulate(reversed([-x for x in last]),initial=0))
                    for _,last in chunks[:c+1])
        assert crest==extra and bound==24*net+crest
        direction = 1 if l<50 else -1
        def replay(code):
            js = split(code)
            assert len(js)==r and max(js)<=c and min(js)>=0 and sum(js)==n
            order = order_for(js,[6]*(r+1))
            return checkpoints(cycle(order,RIGS['loaded'],l))
        assert direction*replay(netword)[0]==net
        assert direction*replay(lowword)[1 if direction==1 else 2]==low
        if status=='pass':
            assert net>=0 and low>-6 and bound>=6 and not example and not event
        else:
            assert status=='fail'
            assert replay(example)[4]==int(event) and direction*int(event)<=0
        outcomes[l,c,n,r] = status
    assert not keys
    print('Certificates and counterexamples',Counter(outcomes.values()))
    for cap in (16,2):
        for levels in ((25,75),LEVELS):
            good = [(n,r) for n in range(10,17) for r in range(1,19) if n<=cap*r
                    and all(outcomes[l,cap,n,r]=='pass' for l in levels)]
            print('cap, levels, cells, orders',cap,levels,len(good),
                  sum(cardinality(n,r,cap) for n,r in good))


def cases():
    header = 'name word gaps dwell level period net low high slip exit used loss full_loss'.split()
    examples = dict(edge=(11,)+(0,)*9,one_more=(12,)+(0,)*9,shortest=(1,)+(2,)*5,
                    paired=(2,)*7,bunched=(14,)+(0,)*6)
    pending = {(key,long,w,l) for key in examples for long in (True,False)
               for w in (1,6) for l in LEVELS}
    seen = {}
    for name, code, lengths, pause, level, *data in table('replay',header):
        word, gaps = split(code), split(lengths)
        long, w, l = gaps[0]>6, int(pause), int(level)
        pending.remove((name,long,w,l))
        assert word==examples[name]
        assert gaps==tuple(7+i%5 if long else 6 for i in range(len(word)+1))
        order = order_for(word,gaps)
        time = sum(abs(x-y)+HALF+(w if y else 6) for x,y in zip((0,)+order,order+(0,)))
        state = checkpoints(cycle(order,RIGS['wait' if w==6 else 'loaded'],l))
        assert seen.setdefault((name,w,l),state)==state
        assert data==list(map(str,(time,*state,state[5]*F(l,400),state[3]*F(l,400))))
    assert not pending
    print('Long-spacing and memory replays verified',len(seen)*2)


if __name__=='__main__':
    if not __debug__:
        raise SystemExit('Assertions required')
    start = process_time()
    first()
    outlets()
    proofs()
    cases()
    print('PASS. CPU seconds', round(process_time()-start,3))
