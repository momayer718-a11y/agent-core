"""Two-pointer classifications, equal-contact orderings and recorded action controls."""
from itertools import permutations,product
from collections import Counter
from math import factorial
from chain import CHAIN,coords,graph,csv_text


def pair(q,c,eps):
    row = []
    for start in range(2*q):
        x,d = start//2,1-2*(start%2)
        when = {}
        while (x,d) not in when:
            when[x,d] = len(when)
            if x==0:
                x = (d-1)%q
            else:
                x,d = (x+c*d-1)%q,eps*d
        assert len(when)<=2*q
        row.append((when.get((0,1),-1),len(when)-when[x,d]))
    return row


def all_actions():
    summary = [('q','c','eps','states','reached','first_failure','longest_success','max_cycle')]
    trials = [('q','c','eps','start','first','cycle')]
    for q in range(3,33):
        for c,eps in product(range(q), (1,-1)):
            r = pair(q,c,eps)
            fail = [i for i,(a,_) in enumerate(r) if a<0]
            summary.append((q,c,eps,len(r),len(r)-len(fail),min(fail,default=-1),
                            max(d for d,_ in r),max(p for _,p in r)))
            trials.extend((q,c,eps,i,t,length) for i,(t,length) in enumerate(r))
    return csv_text(summary),csv_text(trials)


def finals(next_round):
    result = {0:(0,1,0)}
    cycles = 0
    for root in range(1,len(next_round)):
        if root in result:
            continue
        path = []
        positions = {}
        s = root
        while s not in result and s not in positions:
            positions[s] = len(path)
            path.append(s)
            s = next_round[s]
        if s not in result:
            ring = path[positions[s]:]
            anchor = min(ring)
            cycles += 1
            for node in ring:
                result[node] = (anchor,len(ring),0)
            del path[positions[s]:]
        for node in reversed(path):
            k,p,d = result[next_round[node]]
            result[node] = (k,p,d+1)
    assert all(length+depth<=len(next_round) for _,length,depth in result.values())
    return result,cycles


def schedules():
    stats = [('q','order','n','good','bad_cycles','first_bad','max_depth','max_cycle')]
    examples = [('q','order','round','offset','state','edge','next','in_cycle')]
    for q in (3,5):
        g = graph(q,'brake')
        sample = False
        for perm in permutations(range(6)):
            nxt = list(range(len(g)))
            for j in perm:
                nxt = [g[v][j] for v in nxt]
            result,cycles = finals(nxt)
            bad = [k for k,(a,p,t) in result.items() if a!=0]
            tag = ''.join(map(str,perm))
            stats.append((q,tag,len(g),len(g)-len(bad),cycles,min(bad,default=-1),
                          max(t for a,p,t in result.values()),max(p for a,p,t in result.values())))
            if bad and not sample:
                sample = True
                v = min(bad)
                _,size,depth = result[v]
                ring_start = None
                for r in range(depth+size):
                    if r==depth:
                        ring_start = v
                    for offset,e in enumerate(perm):
                        w = g[v][e]
                        examples.append((q,tag,r,offset,v,e,w,int(r>=depth)))
                        v = w
                assert v==ring_start and ring_start!=0
    return csv_text(stats),csv_text(examples)


def run(q,row,seq,record=None):
    # Keep original frames; no renormalization.
    pos = [u//2 for u in row]
    d = [(-1)**u for u in row]
    history = []
    for k,index in enumerate(seq):
        a,b = CHAIN[index]
        move = pos[a]!=pos[b] if record is None else bool(record[k])
        history.append(int(move))
        for j in range(4):
            if j==b and move:
                d[j] *= -1
            else:
                pos[j] = (pos[j]+d[j])%q
    return tuple(zip(pos,d)),tuple(history)


def replay():
    out = [('q','order','brakes','relative','live_network','play_network','live_end','play_end')]
    for q,seq in [(3,(0,4)),(5,(0,0,4))]:
        states = coords(q)
        pattern,tape = run(q,states[1],seq)
        assert len(set(pattern))==1
        a = b = u = v = 0
        for state in states:
            live,_ = run(q,state,seq)
            play,_ = run(q,state,seq,tape)
            a += len(set(live))==1
            b += len(set(play))==1
            u += live[0]==live[3]
            v += play[0]==play[3]
        out.append((q,''.join(map(str,seq)),''.join(map(str,tape)),len(states),a,b,u,v))
    return csv_text(out)


def couplers():
    # For the successful state-1 traces, carry every possible set of local labels.
    rows = [('q','numberings','comparisons','ordered_pairs','commands','correct')]
    for q,seq in [(3,(0,4)),(5,(0,0,4))]:
        commands = success = n = 0
        for labels in product(product((1,-1),range(q)),repeat=4):
            n += 1
            p = [(-s*h)%q for s,h in labels]
            d = [s*(-1 if i==3 else 1) for i,(s,h) in enumerate(labels)]
            def physical(i,x):
                s,h = labels[i]
                return (s*x+h)%q
            for link in seq:
                i,j = CHAIN[link]
                brake = physical(i,p[i])!=physical(j,p[j])
                for k in range(4):
                    if brake and k==j:
                        d[k] = -d[k]
                    else:
                        p[k] = (p[k]+d[k])%q
            for i,j in permutations(range(4),2):
                for key in range(q):
                    wait = (key-p[i])*d[i]%q
                    pick = (p[j]+wait*d[j])%q
                    commands += 1
                    success += physical(i,key)==physical(j,pick)
        rows.append((q,n,n*len(seq),n*12,commands,success))
    return csv_text(rows)


def records():
    return (*all_actions(),*schedules(),replay(),couplers())


if __name__=='__main__':
    from pathlib import Path
    for name,text in zip(('actions','pair','schedules','failed','replay','labels'),records(),strict=True):
        print(name,text.count('\n')-1,len(text))
        if len(text)<3900000:
            Path(name+'.csv').write_text(text)
