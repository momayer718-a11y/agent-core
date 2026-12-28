"""Python 3.14. Rebuild in memory and compare all rows."""
import csv
import io
from pathlib import Path
from random import Random

arms = ('keep','scatter','block','reset')

def play(start, events):
    x = list(start)
    mirror = [1-v for v in x]
    bits = sum(v << i for i,v in enumerate(x))
    trace = [sum(x)]
    for i,d in events:
        j,k = (i+d)%64,(i+2*d)%64
        if x[i] == x[j]:
            x[k] = x[i]
        if mirror[i] == mirror[j]:
            mirror[k] = mirror[j]
        # Independent bit representation, replaying the same draw
        a,b,c = 1<<i,1<<j,1<<k
        if bits & a and bits & b:
            bits |= c
        elif not bits & (a|b):
            bits &= ~c
        assert x[k]+mirror[k]==1 and x[k]==(bits>>k)&1
        trace.append(bits.bit_count())
    assert trace[-1]==sum(x) and 0<=min(trace)<=max(trace)<=64
    return x,trace

def edges(x):
    return sum(a!=b for a,b in zip(x,x[1:]+x[:1]))

def sample(seed):
    rng = Random(seed)
    start = [0,1]*32
    rng.shuffle(start)
    events = [(rng.randrange(64),rng.choice((-1,1))) for _ in range(4608)]
    prior,_ = play(start,events[:512])
    n = sum(prior)
    if n==32:
        yield [seed,n,'tie']+['']*6
        return
    old = int(n>32)
    m = min(n,64-n)
    order = list(range(64))
    Random(seed+10000).shuffle(order)
    for arm,seats in zip(arms,(None,order[:m],[(order[0]+i)%64 for i in range(m)],order[:32])):
        x = [int(v!=old) for v in prior] if seats is None else [int(i in seats) for i in range(64)]
        assert sum(x)==(32 if arm=='reset' else m)
        final,t = play(x,events[512:])
        yield [seed,n,arm,sum(x),edges(x),sum(final),edges(final),max(t),
               next((i for i,v in enumerate(t) if v in (0,64)), -1)]

def build():
    buf = io.StringIO()
    writer = csv.writer(buf,lineterminator='\n')
    writer.writerow('seed prior_ones arm initial walls end endwalls peak unanimous'.split())
    for base in (1000,2000):
        groups = {}
        formed = ties = 0
        for seed in range(base,base+128):
            rows = list(sample(seed))
            if rows[0][2]=='tie':
                ties += 1
                writer.writerows(rows)
                continue
            assert tuple(r[2] for r in rows)==arms
            writer.writerows(rows)
            m = rows[0][3]
            formed += m<=24
            if 2<=m<=24:
                groups[seed] = rows
        print(base,'formed',formed,'ties',ties,'eligible',len(groups))
        for arm,rs in zip(arms,zip(*groups.values())):
            print(arm,'flip tie retain extinct fixed meanWalls',
                  *(sum(test(r[5]) for r in rs) for test in
                    (lambda v:v>32,lambda v:v==32,lambda v:v<32,lambda v:v==0,lambda v:v==64)),
                  round(sum(r[4] for r in rs)/len(rs),2))
        for a,b in ((True,False),(False,True),(True,True)):
            ids = [s for s,g in groups.items() if (g[2][5]>32,g[1][5]>32)==(a,b)]
            print('block scatter',a,b,len(ids),ids[:4])
    return buf.getvalue().encode()

if __name__=='__main__':
    if not __debug__:
        raise RuntimeError('Run without -O')
    if build()!=Path(__file__).with_name('rings.csv').read_bytes():
        raise ValueError('row mismatch')
    print('Verified')
