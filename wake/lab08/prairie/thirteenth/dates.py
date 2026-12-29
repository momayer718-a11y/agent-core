"""Compare cycles without a shared date and count common random continuations."""
from collections import Counter
from fractions import Fraction
from functools import cache
from returns import sweep,rides,ORDERS,digits
from yard import csv,ratio,yard,show

REPORT_AT = (1,3,6,12)
MAX_PAIRS = 250_000


def survival(m,guide,tail,times):
    car = rides(m,guide)

    @cache
    def choices(u):
        return tuple(car(car(car(u,i)[0],j)[0],k)[0] for i,j,k in ORDERS)

    for h in times:
        a,*_,b = tail[h][0]
        curr = {(a,b):1}
        denom = 1
        for t in range(1,max(REPORT_AT)+1):
            found = {}
            stopped = False
            for (u,v),w in curr.items():
                for x,y in zip(choices(u),choices(v)):
                    if x!=y:
                        q = (x,y) if x<y else (y,x)
                        found[q] = found.get(q,0)+w
                if len(found)>MAX_PAIRS:
                    stopped = True
                    break
            if stopped:
                for r in REPORT_AT:
                    if r>=t:
                        yield (h,r,t-1,0,sum(curr.values()),denom,len(curr))
                break
            curr = found
            denom *= 6
            if t in REPORT_AT:
                n = sum(curr.values())
                yield (h,t,t,n,n,denom,len(curr))
    choices.cache_clear()
    car.cache_clear()


def run():
    visits = []
    stories = []
    counts = Counter()
    continuing = Counter()
    totals = Counter()
    events = [[],[],[],[],[]]

    def observe(m,p,guide,order,j,shots,blocked,area,skip,tail,times,cut):
        L,g = m.L,m.g
        weight = 2**L
        tag = 'old' if j==0 else 'other'
        sets = [set(z[0][i] for z in tail) for i in range(5)]
        same = int(sets[0]==sets[4])
        assert same or not sets[0]&sets[4]
        targets = [{m.read[s&m.mask] for s in group} for group in sets]
        N = int(j in targets[4])
        alt = int(any(j in group for group in targets[1:4]))
        alone = int(not N and not alt)
        assert j in targets[0] and same<=N
        fields = L,g,tag,p,m.rest,digits(guide),digits(order),j
        stories.append((*fields,weight,skip,len(tail),show(times),same,N,alt,alone))
        parts = (L,g,tag),('all','all',tag)
        for k in parts:
            counts[k,same,N,alt] += weight
            totals[k] += weight
        for entry in survival(m,guide,tail,times):
            h,t,r,lo,hi,den,n = entry
            visits.append((*fields,*entry))
            for k in parts:
                for name,value in zip(('low','high','censored'),(lo,hi,den*(r<t))):
                    continuing[k,t,name] += Fraction(weight*value,den*len(times))

    for L in (3,4):
        tables = yard(L)
        for g in (2,3):
            for dest,rows in zip(events,sweep(L,g,tables,observe)):
                dest.extend(rows)

    summary = []
    for a,b in ((3,2),(3,3),(4,2),(4,3),('all','all')):
        for tag in ('old','other'):
            k = a,b,tag
            values = [totals[k],
                      sum(counts[k,1,1,v] for v in (0,1)),
                      sum(counts[k,u,1,v] for u in (0,1) for v in (0,1)),
                      sum(counts[k,u,v,1] for u in (0,1) for v in (0,1)),
                      counts[k,0,0,0]]
            rates = []
            for t in REPORT_AT:
                for name in ('low','high','censored'):
                    value = continuing[k,t,name]
                    rates.append(ratio(value/totals[k]) if totals[k] else '-')
            summary.append((*k,*values,*rates))
    scalar = 'L,g,claim,p,rest,guide,order,j,'
    return {
        'dates.csv':csv(scalar+'weight,skip,period,hits,same_cycle,N_ever,alt_ever,alone',sorted(stories)),
        'survival.csv':csv(scalar+'hit,t,last,low,high,denominator,states',sorted(visits)),
        'forget.csv':csv('L,g,claim,cases,same_cycle,N_ever,alt_ever,alone,'+
                         ','.join(f'{name}{t}' for t in REPORT_AT for name in ('low','high','censored')),
                         summary)},events


if __name__=='__main__':
    print(run()[0]['forget.csv'])
