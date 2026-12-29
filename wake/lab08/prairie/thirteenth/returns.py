"""Two passes per regular passenger. The painted guide is immutable."""
from collections import Counter
from fractions import Fraction
from functools import cache
from itertools import permutations,product
from yard import csv,ratio,yard,show
from springs import Springs,CLAIMS

TRIO = (1,2,3)
GUIDES = tuple(k for k in product(TRIO,repeat=4) if len(set(k))==3)
ORDERS = tuple(permutations(TRIO))
COST = tuple(sum(bool((k>>j)&3) for j in (0,2,4)) for k in range(64))


def digits(xs):
    return ''.join(map(str,xs))


def rides(machine,guide):
    options,mask,out = machine.options,machine.mask,machine.exits

    @cache
    def go(s,lane):
        second = guide[out[s&mask][lane]]
        middle,d1 = options(s)[lane]
        end,d2 = options(middle)[second]
        return end,d1|d2,second,out[middle&mask][second]

    return go


def rounds(car,order):
    @cache
    def turn(s):
        drops = second = final = 0
        for lane in order:
            s,d,i,y = car(s,lane)
            drops |= d
            second = (second<<2)|i
            final = (final<<2)|y
        return s,drops,second,final

    return turn


def closed(shots,turn):
    seen = {}
    stream = []
    states = shots
    while states not in seen:
        seen[states] = len(stream)
        a,b,c,d,e = states
        A,B,C,D,E = turn(a),turn(b),turn(c),turn(d),turn(e)
        stream.append((states,A[1],E[1],COST[A[2]^E[2]],COST[A[3]^E[3]]))
        states = A[0],B[0],C[0],D[0],E[0]
    return seen[states],stream


def replay(machine,car,order,f,n):
    seen = set()
    options = machine.options
    while f!=n:
        if (f,n) in seen:
            return -1
        seen.add((f,n))
        for i in order:
            f,_,second,_ = car(f,i)
            n = options(options(n)[i][0])[second][0]
    return len(seen)


def qualify(states,read,mask,area,blocked):
    f,x,y,z,n = states
    j = read[f&mask]
    if j in blocked or j==read[n&mask] or (f^n)&area:
        return -1
    if j in (read[x&mask],read[y&mask],read[z&mask]):
        return -1
    return j


def sweep(L,g,tables,witness=None):
    unit = 2**L
    size = 4**L
    mask = size-1
    hist = Counter()
    events = Counter()
    bill = Counter()
    picked = {}
    sites = differences = cycling = 0
    for rest in range(size):
        m = Springs(L,g,rest,tables)
        read = m.read
        init = []
        for p in range(unit):
            b,D,shots = m.setup(p)
            if b:
                init.append((p,shots,m.plane(D),(b,read[shots[0]&mask],read[rest])))
        for guide in GUIDES:
            run = rides(m,guide)
            for order in ORDERS:
                cycle = rounds(run,order)
                for p,shots,area,blocked in init:
                    skip,stream = closed(shots,cycle)
                    tail = stream[skip:]
                    period = len(tail)
                    live = int(tail[0][0][0]!=tail[0][0][4])
                    left = right = 0
                    for _,d1,d2,_,_ in tail:
                        left |= d1
                        right |= d2
                    wash = int(left==right==mask)
                    hist[skip,period,live,wash] += unit
                    sites += unit
                    differences += live*unit
                    cycling += live*wash*unit
                    if not live or not wash:
                        continue
                    hits = {}
                    for h,(states,*_) in enumerate(tail):
                        j = qualify(states,read,mask,area,blocked)
                        if j>=0:
                            hits.setdefault(j,[]).append(h)
                    if not hits:
                        continue
                    cut = replay(m,run,order,shots[0],shots[4])
                    for j,times in hits.items():
                        every = int(len(times)==period)
                        c = 'old' if not j else 'other'
                        events[c,period,len(times),cut] += unit
                        for h,(states,d1,d2,i,k) in enumerate(tail):
                            gap = ((states[0]^states[4])&mask).bit_count() if h in times else -1
                            bill[c,every,period,gap,i,k] += unit
                        record = (p,rest,digits(guide),digits(order),j,skip,period,show(times),cut)
                        for kind in ('first','slow'):
                            key = c,every,kind
                            sortkey = record if kind=='first' else (-cut,*record)
                            if key not in picked or sortkey<picked[key][0]:
                                picked[key] = (sortkey,record)
                        if witness is not None:
                            witness(m,p,guide,order,j,shots,blocked,area,skip,tail,times,cut)
                cycle.cache_clear()
            run.cache_clear()
        m.options.cache_clear()

    totals = []
    for c in CLAIMS:
        scale = 1+(c=='other')
        den = sites*scale
        some = full = 0
        average = Fraction()
        for (tag,r,h,k),v in events.items():
            if tag==c:
                some += v
                full += v*(r==h)
                average += Fraction(v*h,r)
        assert full<=average<=some<=cycling*scale
        totals.append((L,g,c,den,differences*scale,cycling*scale,some,full,ratio(average/den)))
    return (totals,*[[(L,g,*k,v) for k,v in sorted(a.items())] for a in (hist,events,bill)],
            [(L,g,*k,*item[1]) for k,item in sorted(picked.items())])


def run():
    data = [[],[],[],[],[]]
    for L in (3,4):
        tables = yard(L)
        for g in (2,3):
            for dest,rows in zip(data,sweep(L,g,tables)):
                dest.extend(rows)
    return {
        'return.csv':csv('L,g,claim,worlds,apart,apart_and_wash,some,every,mean',data[0]),
        'cycles.csv':csv('L,g,skip,period,apart,wash,cases',data[1]),
        'cut.csv':csv('L,g,claim,period,hits,replay_meets,cases',data[2]),
        'rerouting.csv':csv('L,g,claim,every,period,gap,changed_return,changed_final,rounds',data[3]),
        'return_examples.csv':csv('L,g,claim,every,kind,p,rest,guide,order,j,skip,period,hits,'
                                  'replay_meets',data[4])}


if __name__=='__main__':
    print(run()['return.csv'])
