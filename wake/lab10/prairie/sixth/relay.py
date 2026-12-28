"""Exact orbits with one optional missed step. No labels are read by a belt."""
from collections import Counter
from functools import lru_cache
from belts import (Meter, bar, classify, line, odds, save, signs, starts,
                   summary, table, tags, triple, update)

class Runs:
    def __init__(self, n, m, s, budget=80_000_000):
        self.n, self.m, self.s = n, m, s
        self.mask = bar(n,s)
        self.budget = budget
        self.meter = Meter()
        self.arcs = 0
        self.next = lru_cache(maxsize=65536)(self.advance)

    def advance(self, a, b, flag, stop):
        self.arcs += 1
        if self.arcs > self.budget:
            raise RuntimeError('arc budget')
        u,v,x,y = update(self.n,self.m,a,b,1,flag)
        if stop:
            assert stop & x
            u ^= stop * 3
            x ^= stop
        return u,v,x,y

    def orbit(self,a,b,mode,cut=-1,cell=-2):
        seen = {}
        rows = []
        while True:
            k = len(rows)
            # Pre-intervention visits cannot close the post-intervention cycle.
            if k > cut:
                if (a,b) in seen:
                    self.meter.bill(k)
                    return rows, seen[a,b]
                seen[a,b] = k
            if k >= 10000:
                raise RuntimeError('trajectory too long')
            full = a & self.mask == self.mask
            flag = odds(a,b) and (mode == 'all' or (mode == 'bar' and full))
            stop = 1 << (cell%self.n) if k == cut else 0
            u,v,x,y = self.next(a,b,flag,stop)
            rows.append((a,b,x,y,full,flag))
            a,b = u,v

def read(run, t):
    rows, i = run
    return rows[t if t<len(rows) else i+(t-i)%(len(rows)-i)]

def same(run, other, t):
    for k in range(t+1):
        a,b,x,y,_,_ = read(run,k)
        c,d,z,w,_,_ = read(other,k)
        if a&3 != c&3 or b != d or (k<t and (x&1 != z&1 or y&1 != w&1)):
            return False
    return True

def alias(n, group):
    # Same initial B, same count on A, and all mouth observations through t.
    for a,run in group.items():
        for t,row in enumerate(run[0]):
            if row[5]:
                for c,other in group.items():
                    if (a.bit_count() == c.bit_count() and not read(other,t)[5]
                            and same(run,other,t)):
                        yield t,a,c

def witness(n,m,a,b,run,t):
    ids = list(tags(n,run[0][:t+1]))
    old = triple(n,ids[t-4],0) if t>=4 else ()
    new = triple(n,ids[t],4)
    return tuple('.'.join(map(str,w)) for w in (old,new))

def proof_rows(n,m,mode,run):
    rows,i = run
    for k,((a,b,x,y,full,fire),beads) in enumerate(zip(rows,tags(n,rows))):
        yield (m,mode,i,k,line(n,a),line(m,b),
               '.'.join(str(beads.get(-j%n,'-')) for j in range(n)),
               int(full),x&1,y&1,int(fire))

def second():
    n = 14
    aa = starts(n,2)
    census = Counter()
    gain = Counter()
    bill,events,aliases,sample = [],[],[],[]
    budget = 80_000_000
    for m in range(6,14):
        lab = Runs(n,m,4,budget)
        for b in starts(m,3):
            group = {}
            for a in aa:
                lab0 = lab.orbit(a,b,'off')
                always = lab.orbit(a,b,'all')
                run = lab.orbit(a,b,'bar')
                group[a] = run
                p,q,r = map(lambda z: summary(*z),(run,lab0,always))
                rows,i = run
                hits = [k for k,row in enumerate(rows) if row[-1]]
                census[m,len(hits)-p[3],p[3],*signs(p,q)] += 1
                gain[m,bool(hits)*1,*signs(r,q),*signs(p,r)] += 1
                if not hits:
                    continue
                t = hits[0]
                u = t-6
                rel = classify(n,rows,t,4)
                lost = int(u>=0 and odds(*rows[u][:2]) and rows[u][3]&1)
                pair = int(u>=0 and rows[u+1][0] & 8193 == 8193)
                can = u>=0 and bool(rows[u][2] & 4096)
                effect = ['']*8
                if can:
                    cut = lab.orbit(a,b,'bar',u)
                    at = read(cut,t)
                    h = summary(*cut)
                    effect = [int(same(run,cut,t)),int(at[5]),
                              int(any(w[5] for w in cut[0])),*h,signs(p,h)[0]]
                    if a == 5461 and b == 1 and m == 6:
                        for mode,tr in zip(('bar','off','all','cut'),(run,lab0,always,cut)):
                            sample.extend(proof_rows(n,m,mode,tr))
                events.append((m,a,b,t,rel,*witness(n,m,a,b,run,t),lost,pair,int(can),
                               *p,*q[:3],*r[:3],*effect))
            aliases.extend((m,b,*tup) for tup in alias(n,group))
        bill.append((*lab.meter.row(m),lab.arcs))
        budget -= lab.arcs
        lab.next.cache_clear()
    assert sum(w[1] for w in bill) <= 3_000_000
    return {
        'turn.csv':table('m,before,in_cycle,A,B,total,count',
                         ((*k,v) for k,v in sorted(census.items()))),
        'priority.csv':table('m,used,all_A,all_B,all_total,bar_vs_all_A,bar_vs_all_B,bar_vs_all_total,count',
                             ((*k,v) for k,v in sorted(gain.items()))),
        'cuts.csv':table('m,a,b,t,relay,old,new,lost,pair,can,A,B,T,fire,offA,offB,offT,allA,allB,allT,match,cut_now,cut_ever,cutA,cutB,cutT,cut_fire,vs_cut_A',
                         events),
        'alias.csv':table('m,b,t,a_yes,a_no',aliases),
        'change.csv':table('m,mode,cycle_start,t,A_forward,B_forward,labels_backward,full,A_go,B_go,grant_A_conflict',
                           sample),
        'second_cost.csv':table('m,worlds,steps,max,computed',bill)
    }

if __name__ == '__main__':
    save(second())
