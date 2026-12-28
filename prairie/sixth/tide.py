"""Passive redistribution between cold wet neighbours, before any signal is sent."""
from collections import Counter
from wet import make, neighbours, edge, table, emit
from pulse import fire, changes

NBR = neighbours(12)
EMPTY = {},set()


def advance(last, landings, no_signal=None, no_water=None, restore=None):
    depth, hot = last
    arrivals = {v for a,v in fire(last,no_signal)}
    if restore is not None:
        arrivals.add(restore)
    q = {a:d-1 for a,d in depth.items() if a not in hot and d>1}
    for v,n in landings.items():
        q[v] = min(12,q.get(v,0)+6*n)
        if n>=2:
            arrivals.add(v)
    new_hot = arrivals & q.keys()
    flows = {(a,b) for a,d in q.items() if d>=5 and a not in new_hot
             for b in NBR[a] if b in q and q[b]<=d-4 and b not in new_hot}
    if no_water is not None:
        flows.remove(no_water)
    for a,b in flows:
        q[a] -= 1
        q[b] += 1
    return (q,new_hot),flows


def baseline(positions):
    steps = [Counter(s) for s in positions]
    flow,states = [],[]
    state = EMPTY
    for actions in steps:
        state,transfers = advance(state,actions)
        states.append(state)
        flow.append(transfers)
    return steps,states,flow


def eligible(states,crossed):
    used = set()
    for t in range(91):
        used.update(crossed[t])
        sends = fire(states[t])
        if t>=6:
            for x,y in sorted(sends,key=lambda pair:edge(*pair)):
                if edge(x,y) in used:
                    continue
                if all(x in d and y in d and x not in hot and y not in hot
                       for d,hot in states[t-6:t]):
                    yield t,x,y
        used.update(edge(*p) for p in sends)


def branch(steps,states,lo,hi,water=None,signal=None,restore=None):
    out = states[:lo]
    for j in range(lo,hi+1):
        new, _ = advance(out[-1] if out else EMPTY,steps[j],
                         no_water=water[1:] if water and j==water[0] else None,
                         no_signal=signal[1:] if signal and j==signal[0]+1 else None,
                         restore=restore[1] if restore and j==restore[0] else None)
        out.append(new)
    return out


def same(a,b,start,end):
    return all(a[j][1]==b[j][1] for j in range(start,end+1))


def check_one(steps,states,flows,t,x,y,late,external,j,a,b):
    # Undoing one exchange in the event round leaves all other round-j transfers intact.
    early = branch(steps,states,j,t+6,water=(j,a,b))
    assert sum(early[j][0].values())==sum(states[j][0].values())
    assert early[j][0][a]==states[j][0][a]+1 and early[j][0][b]==states[j][0][b]-1
    dry = next((r for r in range(j,t+1) if y not in early[r][0]),0)
    before = same(states,early,j,t)
    missed = y not in early[t][0]
    after = same(late,early,t+1,t+6)
    ready = y in early[t+1][0]
    good = bool(external and before and missed and after)
    rescue = sham = -1
    if good and ready:
        assert y not in early[t+1][1] and y in states[t+1][1]
        restored = branch(steps,early,t+1,t+6,restore=(t+1,y))
        rescue = int(same(states,restored,t+1,t+6))
        other = min((p for p in flows[j] if x not in p and y not in p),
                    key=lambda p:edge(*p),default=None)
        if other is not None:
            different = branch(steps,states,j,t+6,water=(j,*other))
            sham = int(same(different,states,j,t+6))
    strict = int(rescue==sham==1)
    return (j,int(a==x),dry,int(before),int(missed),int(after),int(ready),int(good),rescue,sham,strict)


def field(seed,k):
    pos,crossed,_ = make(12,k,seed,96,6)
    steps,states,flows = baseline(pos)
    candidates = list(eligible(states,crossed))
    cuts,drops = [],[]
    for rank,(t,x,y) in enumerate(candidates[:8],1):
        late = branch(steps,states,t+1,t+6,signal=(t,x,y))
        direct = int(y in states[t+1][1] and y not in late[t+1][1])
        when,v,water = changes(states,late,t,x,y)
        assert not when or direct
        attempts = []
        for j in range(t-6,t):
            for a,b in ((x,y),(y,x)):
                if (a,b) in flows[j]:
                    attempts.append(check_one(steps,states,flows,t,x,y,late,when,j,a,b))
        cuts.append((seed,rank,t,x,y,direct,when,v,water,len(attempts),
                     sum(r[7] for r in attempts),sum(r[-1] for r in attempts)))
        drops.extend((seed,rank,*row) for row in attempts)
    counts = (seed,k,len(candidates),len(cuts),sum(r[5] for r in cuts),
              sum(r[6]!=0 for r in cuts),len(drops),sum(r[-4] for r in drops),
              sum(r[-4] and not r[3] for r in drops),sum(r[-1] for r in drops))
    return counts,cuts,drops


WORLD = 'seed k eligible kept direct third drops early backwards strict'
CANDIDATE = 'seed rank t x y direct third cell water drops early strict'
TEST = 'seed rank s forward first_dry prior dry same_after ready early rescue sham strict'


def report():
    fields,choices,details = [],[],[]
    for i in range(8192):
        seed,k = 180000+i,6+6*(i//2048)
        counts,cuts,drops = field(seed,k)
        fields.append(counts)
        choices.extend(cuts)
        details.extend(drops)
        if not (i+1)%1024:
            print(i+1,len(choices),len(details),
                  *[sum(bool(r[j]) for r in fields) for j in (2,5,7,8,9)],flush=True)
    emit('tide.csv',table(WORLD,fields))
    emit('edge.csv',table(CANDIDATE,choices))
    emit('exchange.csv',table(TEST,details))
    print(Counter((r[3],r[-3],r[-2]) for r in details if r[-4]))


if __name__ == '__main__':
    report()
