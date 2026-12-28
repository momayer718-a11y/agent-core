"""Untimed sparks from collisions. Inspect the first eligible seam only."""
from collections import Counter
from wet import emit, table, word, neighbours, edge, make

ADJ = neighbours(12)


def fire(state, ignore=None):
    h, hot = state
    return [(a,b) for a in hot for b in ADJ[a]
            if b in h and b not in hot and (a,b) != ignore]


def deposit(state, arrivals, cap, omit=None, blot=None):
    h, hot = state
    sent = {y for x,y in fire(state,omit)}
    new = {v:q-1 for v,q in h.items() if q>1 and v not in hot}
    for v,num in arrivals.items():
        new[v] = min(cap, new.get(v,0) + 6*num)
        if num>=2:
            sent.add(v)
    if blot is not None:
        new.pop(blot,None)
    return new, sent & new.keys()


def history(pos, cap):
    steps = [Counter(row) for row in pos]
    record = []
    state = {},set()
    for row in steps:
        state = deposit(state,row,cap)
        record.append(state)
    return steps,record


def earliest(states, crossed, span=6, last=90):
    forbidden = set()
    for t in range(last+1):
        forbidden.update(crossed[t])
        attempts = fire(states[t])
        if t>=span:
            eligible = [(edge(a,b),a,b) for a,b in attempts if edge(a,b) not in forbidden
                        and all(a in h and b in h and a not in f and b not in f
                                for h,f in states[t-span:t])]
            if eligible:
                _,x,y = min(eligible)
                return t,x,y
        forbidden.update(edge(a,b) for a,b in attempts)


def alternative(steps, record, cap, begin, end, *, cut=None, erase=None):
    out = record[:begin]
    for j in range(begin,end+1):
        prev = out[-1] if out else ({},set())
        omit = cut[1:] if cut and cut[0]+1==j else None
        blot = erase[1] if erase and erase[0]==j else None
        out.append(deposit(prev,steps[j],cap,omit,blot))
    return out


def equal_elsewhere(a,b,y):
    return a[1]==b[1] and all(a[0].get(i)==b[0].get(i) for i in a[0].keys()|b[0].keys() if i!=y)


def changes(a,b,t,x,y):
    flame = water = 0
    first = -1
    for i in range(t+1,t+7):
        h,f = a[i]
        k,g = b[i]
        diff = (f^g)-{x,y}
        if i>=t+2 and diff and not flame:
            flame = i
            first = min(diff)
        if not water and any(h.get(s)!=k.get(s) for s in (h.keys()|k.keys())-{x,y}):
            water = i
    return flame,first,water


def run(pos,crossed,cap,detail=False):
    steps,states = history(pos,cap)
    hit = earliest(states,crossed)
    if hit is None:
        return None
    t,x,y = hit
    cut = alternative(steps,states,cap,t+1,t+6,cut=hit)
    blot = alternative(steps,states,cap,t-6,t+6,erase=(t-6,y))
    if detail:
        return hit,steps,states,cut,blot
    initial = all(equal_elsewhere(states[i],blot[i],y) for i in range(t-6,t+1))
    final = all(equal_elsewhere(cut[i],blot[i],y) for i in range(t+1,t+7))
    lit,off,dry = (y in ar[t+1][1] for ar in (states,cut,blot))
    flash,v,water = changes(states,cut,t,x,y)
    direct = lit and not off
    assert not flash or direct
    reused = int(any(y in steps[i] for i in range(t-5,t+1)))
    strict = initial and final and direct and not dry and bool(flash)
    rain = [steps[i][y] for i in range(t-5,t+2)]
    return (t,x,y,int(lit),int(direct),flash,v,water,int(initial),int(final),int(dry),int(strict),
            reused,states[t-6][0][y],word(rain),word(states[s][0].get(y,0) for s in range(t-6,t+2)),
            word(blot[s][0].get(y,0) for s in range(t-6,t+2)))


HEADER = 'seed k cap t x y lit direct third cell water prior same_after blot_lit strict refreshed initial rain wet blotted'


def report():
    rows = []
    for ix in range(4096):
        k = 6*(ix//1024+1)
        seed = 170000+ix
        pos,crossed,_ = make(12,k,seed,96,6)
        for cap in (6,12):
            fields = run(pos,crossed,cap) or ('',)*17
            row = (seed,k,cap,*fields)
            assert len(row)==len(HEADER.split())
            rows.append(row)
        if (ix+1)%1024==0:
            for cap in (6,12):
                group = [r for r in rows if r[1:3]==(k,cap) and r[3]!='']
                print(k,cap,len(group),*[sum(bool(r[i]) for r in group) for i in (6,7,8,10,11,12,14)],
                      sum(r[14]*r[15] for r in group),flush=True)
    emit('pulse.csv',table(HEADER,rows))


if __name__ == '__main__':
    report()
