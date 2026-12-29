"""Separate proofs as checks: car waits, event sets, onset assignments."""
from collections import Counter
from functools import lru_cache
from itertools import combinations,product
from pathlib import Path
import json

H = (1,2,3,4,8)
HERE = Path(__file__).resolve().parent


def require(test,which):
    if not test:
        raise ValueError(which)


def rows(name):
    with (HERE/(name+'.jsonl')).open(encoding='utf-8') as f:
        yield from map(json.loads,f)


def schedules(n,p,q,d):
    # Number cars by their order behind the first one stopped. For car j,
    # the blocked interval starts at nominal step j*(p-1), if it exists.
    # Only station departures at or after that step have the shifted time.
    base = p if q else 0
    hold = max(0,q+d-base)
    slips = [max(0,hold-j*(p-2)) for j in range(n)]
    first = q+d+sum(w>0 for w in slips)-int(hold>0)
    period = p if not hold or p==2 else n*p
    end = first+period
    drops = [set() for _ in range(n)]
    for j,wait in enumerate(slips):
        for k in range(0,end,p):
            t = k+(wait if k>=base+j*(p-1) else 0)
            if t<end:
                i = ((k-base)//p-j)%n
                require(t not in drops[i],'coincident carts')
                drops[i].add(t)
    return first,period,slips,drops


def assess(n,first,period,drops):
    rates = [sum(t>=first for t in s) for s in drops]
    require(min(rates)==max(rates)>0,'continued operation')
    lost = [[set() for i in range(n)] for h in H]
    ends = [-1]*len(H)
    for i,j in combinations(range(n),2):
        contacts = sorted(drops[i]^drops[j])
        if not contacts:
            continue
        tail = [t for t in contacts if t>=first]
        if tail:
            while len(contacts)<8:
                tail = [t+period for t in tail]
                contacts.extend(tail)
        for a,h in enumerate(H):
            if len(contacts)<h:
                break
            ends[a] = max(ends[a],contacts[h-1]+5)
            lost[a][i].add(j)
            lost[a][j].add(i)
    ans = []
    for absent,last in zip(lost,ends):
        single = [i for i in range(n) if len(absent[i])==n-1]
        correct = sum(rates[i] for i in range(n) if all(k in absent[i] for k in range(i)))
        back = sum(rates[i] for i in range(n) if all(k in absent[i] for k in range(i+1,n)))
        ans.append([sum(2**i for i in single),max((min(i,n-i) for i in single),default=-1),
                    n*n-sum(map(len,absent)),correct,back,sum(rates),int(len(single)==n),last])
    return ans


def first_check():
    summary = [[0]*5 for h in H]
    inputs = ((n,q,d) for n in range(2,33) for q in range(2) for d in range(1,2*n+1))
    for (n,q,d),row in zip(inputs,rows('ring'),strict=True):
        start,T,slips,drops = schedules(n,2,q,d)
        require([n,2,q,d,start,T,d-q,(n-1)*(d-q)]==
                [row[k] for k in ('n','p','q','d','start','period','hits','queue')],'crowded')
        require(row['words']==[format(sum(2**v for v in line),'x') for line in drops],'departures')
        for i,line in enumerate(drops):
            shifted = {2*k+(d-q)*(k>=q+min(i,n-i)) for k in range(start+T)}
            require(line=={t for t in shifted if t<start+T},'reflection')
        require(row['classes']==(n//2+1 if d>q else 1),'classes')
        require(row['pause_hits']==n*d and row['free']==row['locked']==[0,-1,n*n,1,1,n,0],
                'common transport')
        expected = [rec[:-1] for rec in assess(n,start,T,drops)]
        require(row['scores']==expected,'contact counts')
        for acc,(mask,far,live,ok,rev,total,full) in zip(summary,expected):
            for k,x in enumerate((live<n*n,far>=1,full,ok,total)):
                acc[k] += x
    return summary


def second_check():
    lines = rows('spacing')
    totals = Counter()
    for n in range(2,33):
        for p in range(2,9):
            z = next(lines)
            require((n,p)==(z['n'],z['p']),'spacing')
            inputs = [(0,1)] if p==2 else product(range(p),range(1,2*p+1))
            for (q,d),key in zip(inputs,z['index'],strict=True):
                first,T,slips,drops = schedules(n,p,q,d)
                hits = slips[0]
                low,high = p+slips[1]-hits,p+hits-slips[-1]
                observed = assess(n,first,T,drops)
                require([first,T,hits,sum(slips[1:]),low,high,T//p,observed]==z['profiles'][key],
                        'gap record')
                if p>2:
                    totals['cases'] += 1
                    totals['hold'] += hits>0
                    totals['queue'] += slips[1]>0
                    totals['correct'] += observed[0][3]
                    require(all(x[-2]==bool(hits) for x in observed),'long run')
                if (q,d)==(0,1):
                    lap = n*p
                    erase = [{t for t in s if t<lap}|{lap} for s in drops]
                    require(assess(n,lap,p,erase)==z['reset'],'restore')
                    if p>2:
                        require([k[-1] for k in observed]==
                                [(n-2)*p+5,(n-2)*p+6,(n-1)*p+5,(n-1)*p+6,(2*n-1)*p+6],
                                'first stall')
    require(next(lines,None) is None,'extra records')
    return dict(totals)


@lru_cache(maxsize=100000)
def assignments(hist):
    # Number of outlets grouped by their first delayed nominal slot.
    # Give the next source to an outlet that can still use it.
    if len(hist)==2:
        return int(sum(hist)==0)
    total = 0
    for j in range(3):
        if not hist[j]:
            continue
        rest = list(hist)
        rest[j] -= 1
        if not rest[0]:
            total += hist[j]*assignments(tuple(rest[1:]))
    return total


def certain(onsets):
    # A departure from the true matching is possible exactly on a
    # nontrivial directed cycle of alternative source assignments.
    n = len(onsets)
    reach = [sum(1<<i for i in range(n) if s-2<=i<=s) for s in onsets]
    for k in range(n):
        for i in range(n):
            if reach[i]>>k&1:
                reach[i] |= reach[k]
    return sum(1<<i for i in range(n) if all(i==j or not (reach[i]>>j&reach[j]>>i&1)
                                            for j in range(n)))


def receipts():
    totals = Counter()
    for n,z in zip(range(2,11),rows('receipt'),strict=True):
        require(n==z['n'],'size')
        for r,(count,mask,index) in zip(product(range(3),repeat=n),z['values'],strict=True):
            starts = tuple(i+v for i,v in enumerate(r))
            hist = tuple(starts.count(k) for k in range(n+2))
            unique = all(x==0 or y==2 for x,y in zip(r,r[1:]))
            require(count==assignments(hist) and unique==(count==1),'explanations')
            require(mask==certain(starts),'compulsory')
            totals['conditions'] += 1
            totals['unique'] += unique
            totals['forced'] += mask.bit_count()
            totals['outlets'] += n
            for h,observed in zip(H,z['catalog'][index],strict=True):
                exits = [s%n if 2*(s//n)<h else None for s in starts]
                empty = exits.count(None)
                good = sum(i==x for i,x in enumerate(exits))
                permutation = not empty and len(set(exits))==n
                require(observed==[good,n-empty-good,empty,0,int(permutation)],'slip aliases')
                if h==4:
                    totals['complete'] += permutation
                    totals['false'] += permutation and good<n
                    totals['none_right'] += permutation and good==0
    return dict(totals)
