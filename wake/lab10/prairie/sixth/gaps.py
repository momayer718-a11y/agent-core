"""Matched histories. Off, pressure, one timed grant, gate clock, two swaps."""
from collections import defaultdict
from itertools import product
from math import gcd
from belts import odds, starts, summary, table, save, signs
from relay import Runs, read, same, proof_rows

def families():
    yield (6,)
    for j in range(3,13):
        yield 6,j
    for j,k in product(range(3,9),repeat=2):
        yield 6,j,k

def schedule(gaps):
    m = sum(gaps)
    return m,sum(1 << (-sum(gaps[:j])%m) for j in range(len(gaps)))

def eligible(n):
    required = 1 | (1 << (n-2)) | (1 << (n-4))
    return [a for a in starts(n,2) if a & required == required]

def gate(lab,a,b,timer):
    seen = {}
    rows = []
    age = 7
    while True:
        k = len(rows)
        key = (a,b,age)
        if timer or k > 6:
            if key in seen:
                lab.meter.bill(k)
                return rows,seen[key]
            seen[key] = k
        if k >= 10000:
            raise RuntimeError('gate budget')
        full = a & lab.mask == lab.mask
        win = odds(a,b) and (age == 6 if timer else k == 6)
        u,v,x,y = lab.next(a,b,win,0)
        if timer:
            age = (1 if odds(a,b) else 7) if y&1 else min(7,age+1)
        rows.append((a,b,x,y,full,win))
        a,b = u,v

def diverge(r,s):
    # Beyond both transient parts, agreement for p+q-gcd(p,q) suffices.
    p,q = len(r[0])-r[1],len(s[0])-s[1]
    for t in range(max(r[1],s[1])+p+q-gcd(p,q)):
        if read(r,t)[5] != read(s,t)[5]:
            return t
    return -1

def measure(trip):
    a,b,t,_ = summary(*trip)
    d = gcd(a,b,t)
    return f'{a//d}.{b//d}.{t//d}'

def third():
    out,groups,bill,demo = [],[],[],[]
    budget = 80_000_000
    for n in range(14,19):
        aa = eligible(n)
        for gaps in families():
            m,b = schedule(gaps)
            lab = Runs(n,m,4,budget)
            bins = defaultdict(list)
            for a in aa:
                off = lab.orbit(a,b,'off')
                bar = lab.orbit(a,b,'bar')
                once = gate(lab,a,b,False)
                clock = gate(lab,a,b,True)
                x,y = read(off,9)[:2]
                v,w = read(once,9)[:2]
                take = lab.orbit(x,w,'off')
                give = lab.orbit(v,y,'off')
                paths = [off,bar,once,clock,take,give]
                rates = list(map(measure,paths))
                p = summary(*bar)
                r = summary(*clock)
                hit = int(read(bar,6)[5])
                fired = sum(row[5] for row in bar[0])
                bins[a.bit_count()].append((a,bar,hit,rates[0],rates[2]))
                out.append((n,m,a,b,hit,fired-p[3],p[3],r[3],diverge(bar,clock),*rates))
                if n == 14 and a == 5461 and b == 137 and m == 13:
                    for name,tr in zip(('off','bar','once','clock','take','give'),paths):
                        demo.extend(proof_rows(n,m,name,tr))
            for k,vals in sorted(bins.items()):
                ids = {i:[a for a,_,f,_,_ in vals if f==i] for i in (0,1)}
                eq = all(same(vals[0][1],run,6) for _,run,_,_,_ in vals)
                contest = all(odds(*read(run,6)[:2]) for _,run,_,_,_ in vals)
                groups.append((n,m,b,k,len(vals),int(eq),int(contest),
                               len(ids[1]),min(ids[1],default=''),min(ids[0],default=''),
                               len(set(z[3] for z in vals)),len(set(z[4] for z in vals))))
            bill.append((n,*lab.meter.row(m),b,lab.arcs))
            budget -= lab.arcs
            lab.next.cache_clear()
    assert sum(w[2] for w in bill) + 1_071_110 <= 3_000_000
    return {
        'swap.csv':table('n,m,a,b,at6,pre,rep,clock_rep,diff,off,bar,once,clock,take,give',out),
        'groups.csv':table('n,m,b,k,size,same,contest,hits,a_yes,a_no,off_rates,once_rates',groups),
        'transfer.csv':table('m,mode,cycle_start,t,A_forward,B_forward,labels_backward,full,A_go,B_go,grant_A_conflict',demo),
        'third_cost.csv':table('n,m,worlds,steps,max,b,computed',bill)
    }

if __name__ == '__main__':
    save(third())
