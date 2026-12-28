"""Parallel traffic. Only the caller records events. Run in an empty directory."""
from collections import Counter
from functools import cache
from itertools import product
from pathlib import Path

def table(header, rows):
    return header + '\n' + ''.join(','.join(map(str, r)) + '\n' for r in rows)

def save(files):
    for name, data in files.items():
        with Path(name).open('x') as f:
            f.write(data)

def rot(w, n, h=1):
    h %= n
    return ((w << h) & ((1 << n) - 1)) | (w >> (n-h))

def starts(n, gap):
    return [w for w in range(1, 1 << n)
            if all(not w & rot(w, n, h) for h in range(1, gap))]

def bar(n, s):
    if s == -1:
        return 1 << n
    return sum(1 << ((-s-j) % n) for j in range(3))

@cache
def motion(n, w):
    moving = w & ~rot(w, n, -1)
    return moving, (w ^ moving) | rot(moving, n)

def update(n, m, a, b, tail, push):
    x, u = motion(n, a)
    y, v = motion(m, b)
    if tail and b & 2 and x & 1:
        x ^= 1
        u ^= 3
    if x & y & 1:
        if push:
            y ^= 1
            v ^= 3
        else:
            x ^= 1
            u ^= 3
    return u, v, x, y

def odds(a, b):
    return (a & 3) == (b & 3) == 1

class Meter:
    def __init__(self):
        self.steps = self.worlds = self.longest = 0
    def bill(self, steps):
        self.worlds += 1
        self.steps += steps
        self.longest = max(self.longest, steps)
        if self.steps > 100_000_000 or steps > 10000:
            raise RuntimeError("state budget")
    def row(self, name):
        return name, self.worlds, self.steps, self.longest

def path(n, m, a, b, tail, s, meter):
    mask = bar(n, s)
    seen = {}
    rows = []
    while (a,b) not in seen:
        if len(rows) >= 10000:
            raise RuntimeError("orbit budget")
        seen[a,b] = len(rows)
        full = a & mask == mask
        u,v,x,y = update(n,m,a,b,tail,full)
        rows.append((a,b,x,y,full,full and odds(a,b)))
        a,b = u,v
    i = seen[a,b]
    meter.bill(len(rows))
    return rows, i

def summary(rows, i):
    ca = cb = fire = 0
    for _,_,x,y,_,f in rows[i:]:
        ca += x & 1
        cb += y & 1
        fire += f
    return ca, cb, len(rows)-i, fire

def signs(p, q):
    a,b,t,_ = p
    c,d,u,_ = q
    return tuple((v > 0) - (v < 0)
                 for v in (a*u-c*t,b*u-d*t,(a+b)*u-(c+d)*t))

def tags(n, rows):
    # Labels are the initial cells of the beads. They never enter update().
    beads = {i:i for i in range(n) if rows[0][0] >> i & 1}
    for a,b,x,y,full,fire in rows:
        assert a == sum(1 << i for i in beads)
        yield beads
        beads = {(i+(x>>i & 1))%n:j for i,j in beads.items()}

def triple(n, beads, s):
    return tuple(beads.get((-s-i)%n, -1) for i in range(3))

def classify(n, rows, t, s):
    if t < s:
        return 0
    ids = list(tags(n, rows[:t+1]))
    chain = [triple(n, ids[t-s+j], j) for j in range(s+1)]
    if any(-1 in r for r in chain):
        return 0
    return 1 if set(chain[0]) & set(chain[-1]) else 2

def line(n,a):
    return ''.join(str(a >> i & 1) for i in range(n))

def examples(cases):
    for kind,(t,a,b,s,rows,i) in sorted(cases.items()):
        for k,((u,v,x,y,full,f),beads) in enumerate(zip(rows,tags(12,rows))):
            yield (kind,s,a,b,i,k,line(12,u),line(12,v),
                   '.'.join(str(beads.get(-j%12,'-')) for j in range(12)),
                   int(full),x&1,y&1,int(f))

def keep(cases, name, key):
    if name not in cases or key[:4] < cases[name][:4]:
        cases[name] = key

def first():
    n = 12
    aa, bb = starts(n,2), starts(n,3)
    stats = Counter()
    kinds = Counter()
    cases = {}
    meters = []
    for tail in (0,1):
        meter = Meter()
        for a,b in product(aa,bb):
            ref, j = path(n,n,a,b,tail,-1,meter)
            q = summary(ref,j)
            for s in range(10):
                rows, i = path(n,n,a,b,tail,s,meter)
                p = summary(rows,i)
                z = signs(p,q)
                hit = next((k for k,r in enumerate(rows) if r[-1]),-1)
                if hit == -1:
                    label = 'miss' if any(r[4] for r in rows) else 'empty'
                    relay = -1
                    assert z == (0,0,0) and rows[-1][:2] == ref[-1][:2]
                else:
                    label = 'repeat' if p[3] else 'once_or_finite'
                    relay = classify(n,rows,hit,s)
                    key = (hit,a,b,s,rows,i)
                    keep(cases,'first',key)
                    if relay == 2:
                        keep(cases,'exchange',key)
                    if p[3]:
                        keep(cases,('slower','equal','faster')[1+z[0]],key)
                stats[tail,s,label,relay,*z] += 1
                kinds[tail,s,a.bit_count(),b.bit_count(),label,*z] += 1
        meters.append(meter.row('long' if tail else 'short'))
    assert sum(x[1] for x in meters) <= 1_000_000
    return {
        'offsets.csv':table('tail,s,kind,relay,A,B,total,count',
                            ((*k,v) for k,v in sorted(stats.items()))),
        'density.csv':table('tail,s,na,nb,kind,A,B,total,count',
                            ((*k,v) for k,v in sorted(kinds.items()))),
        'traces.csv':table('case,s,a0,b0,cycle_start,t,A_forward,B_forward,labels_backward,full,A_go,B_go,fire',
                           examples(cases)),
        'first_cost.csv':table('series,worlds,steps,max',meters)
    }

if __name__ == '__main__':
    save(first())
