"""Choose each seam when it receives water. No future event is used in registration."""
from collections import Counter
from wet import edge, emit, make, table
from pulse import fire, changes
from tide import NBR, baseline, branch, check_one, same


def register(states,flows,crossed):
    touched, selected = set(),set()
    for s in range(91):
        touched.update(crossed[s])
        touched.update(edge(a,b) for a,b in fire(states[s]))
        if s<6:
            continue
        d,f = states[s]
        arrivals = Counter(b for a,b in flows[s])
        outgoing = {a for a,b in flows[s]}
        for x,y in sorted(flows[s],key=lambda p:edge(*p)):
            if d[y]!=2 or arrivals[y]!=1 or y in outgoing:
                continue
            ab = edge(x,y)
            if ab in touched or ab in selected:
                continue
            if all(x in q and y in q and x not in h and y not in h
                   for q,h in states[s-6:s+1]):
                selected.add(ab)
                yield s,x,y


def opportunity(states,crossed,s,x,y):
    for j in range(s+1,s+7):
        d,h = states[j]
        if edge(x,y) in crossed[j]:
            return 0,'crossed'
        if x not in d or y not in d:
            return 0,'dry'
        if y in h:
            return 0,'receiver'
        if x in h:
            return j,'sent'
    return 0,'quiet'


def transfer(states,steps,at,end,src,dst):
    original,h = states[at]
    d = original.copy()
    assert d[src]>=2 and d.get(dst,0)<12 and src not in h and dst not in h
    d[src] -= 1
    d[dst] = d.get(dst,0)+1
    assert sum(original.values())==sum(d.values())
    return branch(steps,states[:at]+[(d,h)],at+1,end)


def rewired(steps,base,flows,missed,s,t,x,y):
    after = missed[s][0]
    eligible = sorted(z for z in NBR[y] if z!=x and z not in missed[s][1] and after.get(z,0)>=2)
    substitute = []
    for z in eligible:
        other = transfer(missed,steps,s,t+6,z,y)
        assert other[s][0][y]==base[s][0][y]
        substitute.append((z,int(same(other,base,s,t+6))))
    d,h = missed[s+1]
    delay = -1
    if x not in h and y not in h and d.get(x,0)>=2 and d.get(y,0)<12:
        other = transfer(missed,steps,s+1,t+6,x,y)
        delay = int(same(other,base,s,t+6))
    return substitute,delay


def return_path(steps,base,t,x,y):
    later = branch(steps,base,t+1,len(steps)-1,signal=(t,x,y))
    # Recover exchanges for both trajectories directly from the previous frame.
    from tide import advance
    first,second,diff = 0,0,0
    for j in range(t+2,len(steps)):
        def read(frames):
            d,h = frames[j]
            live = x in d and y in d and x not in h and y not in h
            _,transfers = advance(frames[j-1],steps[j])
            flow = int((x,y) in transfers)-int((y,x) in transfers)
            return live,flow
        p,m = read(base)
        q,n = read(later)
        if p and not first:
            first = j
        if q and not second:
            second = j
        if m!=n and not diff:
            diff = j
    return first,second,diff


def run(seed,k):
    pos,crossed,_ = make(12,k,seed,102,6)
    steps,base,flows = baseline(pos)
    selected = list(register(base,flows,crossed))
    events = []
    interventions = []
    for rank,(s,x,y) in enumerate(selected[:2],1):
        t,reason = opportunity(base,crossed,s,x,y)
        event = [seed,rank,s,x,y,reason,t]
        if not t:
            events.append(event+['']*6)
            continue
        later = branch(steps,base,t+1,t+6,signal=(t,x,y))
        target = int(y in base[t+1][1] and y not in later[t+1][1])
        when,v,w = changes(base,later,t,x,y)
        check = check_one(steps,base,flows,t,x,y,later,when,s,x,y)
        first_dry,before,missing,after,ready,early,recover,sham,strict = check[2:]
        fresh = int(any(y in steps[j] for j in range(s+1,t+1)))
        events.append(event+[target,when,first_dry,early,strict,fresh])
        if not early:
            continue
        missed = branch(steps,base,s,t+6,water=(s,x,y))
        choices,delay = rewired(steps,base,flows,missed,s,t,x,y)
        back = return_path(steps,base,t,x,y)
        interventions.append((seed,rank,s,t,x,y,ready,recover,sham,len(choices),
                              sum(v for z,v in choices),' '.join(f'{z}={v}' for z,v in choices),
                              delay,*back))
    return (seed,k,len(selected),len(events)),events,interventions


def report():
    worlds,events,actions = [],[],[]
    for i in range(16384):
        row,new,extra = run(200000+i,6+6*(i//4096))
        worlds.append(row)
        events.extend(new)
        actions.extend(extra)
        if (i+1)%2048==0:
            print(i+1,len(events),len(actions),flush=True)
    emit('press.csv',table('seed k eligible kept',worlds))
    emit('trials.csv',table('seed rank s x y cause t direct third first_dry early strict fresh',events))
    emit('shift.csv',table('seed rank s t x y ready rescue sham options matched sources delay rewet rewet_cut changed_flow',actions))
    print(Counter(r[5] for r in events))
    print('outcomes',Counter((a[9],a[10],a[12]) for a in actions))


if __name__=='__main__':
    report()
