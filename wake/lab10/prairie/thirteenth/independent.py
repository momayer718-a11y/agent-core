"""Independent work balances, event times and torque equilibrium.
This file reads the tables directly. No imports from the forward experiments.
"""
from collections import Counter
import csv
from fractions import Fraction as Q
from functools import lru_cache
from itertools import product, permutations
from math import lcm
from pathlib import Path


def read(name):
    with Path(name+'.csv').open() as stream:
        rows = csv.reader(stream)
        next(rows)
        yield from rows


def same(source, expected):
    found = next(source)
    text = ['' if value is None else str(value) for value in expected]
    assert found == text, (found,text)


def hoists(m,j,b,c,w,h,g,q4,arm,f2):
    # Integrate with respect to winding distance at the near end.
    lead = 1+g
    effort = w if arm in ('fixed','cargo','friction') else 0
    transfer = Q(min(f2,effort),2)
    excess = Q(effort-2*transfer,b+c+transfer)
    cost = b+c+effort-transfer
    original = Q(q4,4)
    if not j:
        split = Q(0)
    elif not excess or arm=='fixed':
        split = Q(h)
    else:
        split = min(Q(h),(j-original)/excess)
    diff = split*excess
    phase = original + (diff if arm!='fixed' else 0)
    k = int(phase)
    entry = k == j
    duration = (lead*(b+c+c*(j==0)) + split*cost +
                (h-split)*(b+2*c+effort) + b+c+c*entry)
    remote = 2*c*(lead+h+1)+c*diff
    heat = transfer*diff
    loss = m*duration-remote-heat-effort*h
    parts = 3+(g>0)+k-int(k>0 and phase==k and split==h)
    return (0,k,k,k,phase-k,duration,w*h*int(arm in ('cargo','fixed','balance')),
            w*h*int(arm=='balance'),w*h*int(arm=='friction'),remote,loss,heat,
            Q(1,b+c+c*entry),int(entry),parts)


def check_single():
    single = {name:read('first_'+name) for name in
              ('cargo','empty','hook','fixed','balance','friction')}
    dry = {z:read('drag'+str(z)) for z in (1,2,4)}
    n = 0
    for m in range(2,7):
        for rest in product(range(m),(1,2,4),(1,2),range(1,7),range(1,7),(0,2),range(4)):
            key = m,*rest
            for arm,source in single.items():
                same(source,(*key,*hoists(*key,arm,0)))
            for z,source in dry.items():
                same(source,(*key,*hoists(*key,'cargo',z)))
            n += 1
    assert n==34560 and all(next(src,None) is None for src in [*single.values(),*dry.values()])
    print('independent work integrals',n,'x 9',flush=True)


def cycle(m,b,c,w,h,f2,arm):
    # Two growing intervals eat the remaining path. Work per shaft = elapsed time.
    if arm=='empty':
        w = 0
    f = Q(f2,2)
    B = b+2*c
    a = min(f,Q(w*(m-1),2*m))
    near = B+w-2*a
    rest = B+2*a/(m-1)
    rate = 1/rest-1/near
    trigger = h*near*rate >= 1
    one = 1/rate if trigger else h*near
    first = 2*B+one if trigger else None
    extra = (h-one/near)*(B+w)
    off = 2*B+one+extra
    full = trigger and f<c and arm=='moving'
    fast = 1/(B-c+f) if full else Q(1,B)
    slow = 1/(B+c-f) if full else Q(1,B)
    sweep = (m-2)/(fast-slow) if full else Q(0)
    after = max(extra,sweep)+1
    end = 2*B+one+after
    angles = (2*m + one*(1/near+(m-1)/rest) + Q(extra,B+w)
              + (after-extra)/B + after*Q(m-1,B)
              + sweep*(fast+slow-Q(2,B)))
    expense = b*angles
    heat = f*(2*one*rate+int(full)*(m-2))
    remote = m*end-w*h-heat-expense
    times = {B,2*B,off,end}
    final = [(i+1)%m for i in range(m)]
    initial = final.copy()
    last = first
    if trigger:
        times.add(first)
        final[0],final[-1] = 0,m-1
    top = final.copy()
    if full:
        last = first+sweep
        final = list(range(m))
        times.add(last)
        for pace in (fast-Q(1,B),Q(1,B)-slow):
            for k in range(1,m-1):
                when = first + k/pace
                if when >= last:
                    break
                times.add(when)
        if off >= last:
            top = final.copy()
        else:
            left = int(extra*(fast-Q(1,B)))
            right = int(extra*(Q(1,B)-slow))
            for k in range(1,1+left):
                top[k] = k
            for k in range(m-1-right,m-1):
                top[k] = k
    fmt = lambda seq: ''.join(map(str,seq))
    support = initial if arm=='parallel' else final
    steps = m if full else 2*int(trigger)
    return (first,off,last,fmt(top),fmt(final),fmt(support),steps,end,w*h,
            remote,expense,heat,len(times))


def check_ring():
    sources = {a:read('ring_'+a) for a in ('moving','parallel','empty')}
    totals = Counter()
    for key in product(range(4,11),(1,2),(1,2),range(1,11),range(1,7),range(6)):
        for arm,src in sources.items():
            data = cycle(*key,arm)
            same(src,(*key,*data))
            if arm == 'moving':
                m = key[0]
                seen = sum(str(i)==x for i,x in enumerate(data[3]))
                totals['all'] += (data[6]==m)
                totals['after'] += (seen==2 and data[6]==m)
                totals['after with cost'] += (seen==2 and data[6]==m and key[-1]>0)
                totals['any late'] += (data[2] is not None and data[2]>data[1])
    assert totals == {'all':3604,'after':1276,'after with cost':954,'any late':2558}
    assert all(next(src,None) is None for src in sources.values())
    print('independent propagation times',dict(totals),flush=True)


@lru_cache(maxsize=50000)
def resistance(route, prices, load, f2):
    """Enumerate static forests and saturated clutches, torques in units of 1/24."""
    demand = [24*(1+p) for p in prices]
    demand[0] += 24*load
    contacts = []
    for i,j in enumerate(route):
        demand[j] += 24*prices[i]
        if i != j:
            contacts.append((i,j))
    if not f2:
        return tuple(demand)
    cap = 12*f2
    # A closed loop of interior transfers can circulate to a bound without
    # changing net forces. It therefore suffices to search free edges in a forest.
    for state in product((0,1,-1),repeat=len(contacts)):
        fixed = []
        forest = [[] for _ in range(4)]
        d = demand.copy()
        connected = [{i} for i in range(4)]
        for (u,v),sign in zip(contacts,state):
            if sign:
                if sign < 0:
                    u,v = v,u
                d[u] -= cap
                d[v] += cap
                fixed.append((u,v))
            elif v in connected[u]:
                break
            else:
                forest[u].append(v)
                forest[v].append(u)
                group = connected[u] | connected[v]
                for k in group:
                    connected[k] = group
        else:
            q = tuple(sum(d[k] for k in part)//len(part) for part in connected)
            if any(q[u]<q[v] for u,v in fixed) or min(q)<=0:
                continue
            def transfer(i,parent):
                z = d[i]-q[i]
                for k in forest[i]:
                    if k != parent:
                        sub = transfer(k,i)
                        if sub is None or abs(sub)>cap:
                            return None
                        z += sub
                return z
            if all(transfer(i,-1)==0 for i in range(4) if i==min(connected[i])):
                return q
    raise ArithmeticError('no static solution')


@lru_cache(maxsize=50000)
def unit(route,prices,load,f2):
    q = resistance(route,prices,load,f2)
    # An artificial step of L/12 time advances each shaft an even integer.
    scale = lcm(*q)
    move = tuple(2*scale//x for x in q)
    rise = tuple((move[i]+move[v])//2 for i,v in enumerate(route))
    gap = tuple(abs(move[i]-move[v]) for i,v in enumerate(route))
    return scale,move,rise,gap


def resolve(rails,w,h,f2,c=1,s=None,mode='constant'):
    """Remaining distances share a denominator. No floating-point times."""
    initial = 1+2*c
    indices = [0]*4
    ports = tuple(r[0] for r in rails)
    tooth = [1]*4
    height = [2]*4
    dist = h
    clock = 24*initial
    den = 1
    drag = 8
    extra = 16*(c-1)
    lands = [None]*4
    first = last = off = marker = at_top = quiet = tie = prior = None
    after = 0
    segments = 2
    while True:
        prices = tuple(c if land is None else 1 for land in lands)
        scale,x,rise,gap = unit(ports,prices,w if dist else 0,f2)
        watch = s is not None and (marker is None or mode!='constant')
        a,b = (dist,x[0]) if dist else (1,0)
        for i in range(4):
            if tooth[i]*b < a*gap[i]:
                a,b = tooth[i],gap[i]
            if watch and lands[i] is None and (s*den-height[i])*b < rise[i]*a:
                a,b = s*den-height[i],rise[i]
        if not b:
            break
        assert a>0 and segments<127
        segments += 1
        den *= b
        clock = clock*b + scale*a
        if dist:
            dist = dist*b-x[0]*a
        drag = drag*b+sum(x)*a
        extra = extra*b+2*sum((p-1)*step for p,step in zip(prices,rise))*a
        for i in range(4):
            tooth[i] = tooth[i]*b - gap[i]*a
            height[i] = height[i]*b + rise[i]*a
        new = [i for i in range(4) if not tooth[i]]
        arriving = [i for i in range(4) if watch and lands[i] is None and height[i]==s*den]
        t = Q(clock,12*den)
        if arriving:
            if marker is None:
                prior = ''.join(map(str,ports))
                quiet,tie,marker = int(max(gap)==0),len(new),t
            if mode != 'constant':
                for i in (range(4) if mode=='together' else arriving):
                    lands[i] = t
        if new:
            first = t if first is None else first
            last = t
            if marker is not None and t>marker:
                after += len(new)
        for i in new:
            tooth[i] = den
            indices[i] += 1
        ports = tuple(r[k] for r,k in zip(rails,indices))
        if not dist and off is None:
            off = t
            at_top = ''.join(map(str,ports))
    assert min(x)==max(x) and not dist
    trace_end = Q(clock,12*den)+1
    step = Q(12*x[0],scale)
    expense = Q(drag,den)+4*step
    baseline = 2*Q(sum(height),den)+8*step
    more = Q(extra,den)+8*(prices[0]-1)*step
    heat = Q(f2,2)*(sum(indices)+4-Q(sum(tooth),den))
    final = ''.join(map(str,ports))
    assert expense+baseline+more+heat+w*h==4*trace_end
    if s is None:
        return (first,off,last,at_top,final,final,sum(indices),trace_end,w*h,
                baseline,expense,heat,segments+1)
    return (off,marker,prior,quiet,tie,*lands,after,last,final,sum(indices),
            trace_end,w*h,baseline,more,expense,heat,segments+1)


def arrangements():
    options = []
    for i in range(4):
        seq = [(left,*tail) for left in range(4) if left==(i+1)%4
               for tail in permutations([k for k in range(4) if k!=left])]
        options.append(seq)
    return [(r,tuple(''.join(map(str,t)) for t in r)) for r in product(*options)]


def check_orders():
    schemes = arrangements()
    count = Counter()
    for f2 in (0,1,2):
        source = read('order'+str(f2))
        for w in range(1,7):
            past = {}
            for h in range(1,4):
                for scheme,code in schemes:
                    data = resolve(scheme,w,h,f2)
                    same(source,(w,h,*code,*data))
                    count['rows'] += 1
                    end = data[4]
                    if f2 < 2:
                        assert len(set(end))==4
                    if data[6] and scheme[0][1]==0 and scheme[3][1]==1:
                        assert end=='0231'
                        count['trap'] += 1
                    if h>1 and past[code]=='0123' and end!='0123':
                        count['loss'] += 1
                    past[code] = end
        assert next(source,None) is None
    assert count=={'rows':69984,'trap':4320,'loss':415},count
    print('independent orders',dict(count),flush=True)


def check_shelves():
    schemes = arrangements()
    counts = Counter()
    quiet = Counter()
    for f2,s in product((0,1),(10,26)):
        sources = {mode:read(f'{mode}_{f2}_{s}') for mode in
                   ('separate','together','constant','empty')}
        for c in (2,6,7,10,11,14):
            for scheme,code in schemes:
                case = {}
                for mode,source in sources.items():
                    w = 0 if mode=='empty' else 2*c+3
                    data = resolve(scheme,w,1,f2,c,s,mode)
                    same(source,(c,*code,*data))
                    case[mode] = data
                different = case['separate']
                counts['pairs'] += 1
                counts['all'] += different[11]=='0123'
                counts['constant'] += case['constant'][11]=='0123'
                counts['together'] += case['together'][11]=='0123'
                old = case['constant'][11]=='0123'
                assert old == (case['together'][11]=='0123')
                if old:
                    assert different[11]=='0123'
                if different[3] and different[2]!='0123':
                    quiet['wrong'] += 1
                    quiet['later motion'] += int(different[9]>0)
                    quiet['all'] += int(different[11]=='0123')
                assert case['empty'][11]=='1230'
                assert different[0]<different[1]
                if scheme[0][1]==0 and scheme[3][1]==1:
                    assert case['constant'][11]==case['together'][11]=='0231'
                    assert (different[9]>0)==(2*c>=14+7*f2)
                    counts['restarted'] += int(different[9]>0)
                    counts['saved'] += int(different[11]=='0123')
        assert all(next(src,None) is None for src in sources.values())
        print('independent shelves',f2,s,counts['pairs'],flush=True)
    assert quiet=={'wrong':20936,'later motion':6136,'all':3854}
    assert counts=={'pairs':31104,'all':14006,'constant':10152,'together':10152,
                    'restarted':1728,'saved':888},counts


def check():
    check_single()
    check_ring()
    check_orders()
    check_shelves()


if __name__ == '__main__':
    check()
