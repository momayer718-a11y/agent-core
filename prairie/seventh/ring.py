"""One missed kick or a withdrawal on each phase of a named cycle."""
from collections import Counter, defaultdict
import csv
from chain import boards, remove, BOUND
from drum import build, select, update, emit
from world import ROOT

STATS = ("gap","live","eventual","return","prefix","period")
INFO = "ring seed initial_heavy initial_light target old starts prefix length hits"
META = "ring phase edge heavy light q0 q1 q2 q3 q4 q5"


def title(*names):
    return META+" "+" ".join(name+"_"+m for name in names for m in STATS)


def advance(scene,state,allowed=None):
    x,a,b,q = state
    n,h,f,g,k = scene
    arm = bool(q[x]) if allowed is None else allowed
    kick = arm and b//4==(x+3)%n
    z,i = f[a]
    v,l = (k if kick else g)[b]
    ttl = tuple(h if col in (i,l) else max(0,t-1) for col,t in enumerate(q))
    return ((x+1)%n,z,v,ttl),kick


def orbit(scene,start):
    states,indices = [],{}
    while start not in indices:
        if len(states)>=BOUND:
            raise ValueError("no cycle within budget")
        indices[start] = len(states)
        states.append(start)
        nxt,hit = advance(scene,start)
        other,signals = update(scene,start)
        assert nxt==other and hit==signals[0]
        start = nxt
    prefix = indices[start]
    tail = states[prefix:]
    at = tail.index(min(tail))
    return prefix,tuple(tail[at:]+tail[:at])


def groups():
    starts = defaultdict(list)
    with (ROOT/"echo.csv").open() as fd:
        for row in csv.DictReader(fd):
            if (row["live"],row["unknown"])==("1","0"):
                seed,a,b = (int(row[k]) for k in ("seed","heavy","light"))
                scene = boards(seed)
                index,state = select(scene,(0,a,b,(0,)*6))
                assert index[0]==int(row["step"]) and index[1]==int(row["edge"])
                prefix,cycle = orbit(scene,state)
                starts[seed,state[0],False,cycle].append((a,b,prefix))
    assert sum(map(len,starts.values()))==68
    scene,origin = build(293135)
    label,state = select(scene,origin)
    assert label[:2]==(45,2)
    prefix,cycle = orbit(remove(scene),advance(scene,state)[0])
    starts[293135,2,True,cycle].append((*origin[1:3],prefix+1))
    for identity,entries in sorted(starts.items(),key=lambda v:(v[0][2],*v[0][:2],v[0][3])):
        seed,x,old,cycle = identity
        scene = remove(build(seed)[0]) if old else boards(seed)
        yield seed,x,old,cycle,scene,entries


def challenge(scene,cycle,phase,target,skip=False,tape=False):
    state = cycle[phase]
    dates = {}
    gap = last = back = 0
    for t in range(1,BOUND+1):
        p = (phase+t-1)%len(cycle)
        x = state[0]
        command = bool(cycle[p][-1][x]) if tape else None
        if skip and t==1:
            assert advance(scene,state)[1]
            command = False
        state,_ = advance(scene,state,command)
        p = (p+1)%len(cycle)
        if state==cycle[p] and not back:
            back = t
        if not state[-1][target]:
            gap = gap or t
            last = t
        key = p,state
        if key in dates:
            cut = dates[key]
            return gap,int(not gap),int(last<=cut),back,cut,t-cut
        dates[key] = t
    return gap,-1,-1,back,-1,0


def sweep():
    ids,stops,trips = [],[],[]
    for ring,(seed,target,old,cycle,scene,entries) in enumerate(groups(),1):
        off = remove(scene)
        n,h,f,g,k = scene
        partial = n,h,[(z,-1 if edge==target else edge) for z,edge in f],g,k
        hits = 0
        for phase,state in enumerate(cycle):
            x,a,b,q = state
            base = (ring,phase,x,a,b,*q)
            assert q[target]>0
            out,hit = advance(scene,state,bool(q[x]))
            assert out==cycle[(phase+1)%len(cycle)] and (out,hit)==advance(scene,state)
            if not old:
                both = [challenge(w,cycle,phase,target) for w in (off,partial)]
                stops.append((*base,*both[0],*both[1]))
            if hit:
                hits += 1
                natural,tape = (challenge(scene,cycle,phase,target,True,use_tape) for use_tape in (False,True))
                assert not tape[3]
                trips.append((*base,*natural,*tape))
        a,b,prefix = entries[0]
        ids.append((ring,seed,a,b,target,int(old),len(entries),prefix,len(cycle),hits))
    return ids,stops,trips


def main():
    ids,stops,trips = sweep()
    emit("ring.csv",INFO,ids)
    emit("curve.csv",title("all","target"),stops)
    emit("loop.csv",title("real","tape"),trips)
    for info in ids:
        i = info[0]
        cuts = Counter((r[12:14],r[18:20]) for r in stops if r[0]==i)
        missed = Counter((r[12:14],bool(r[14]),r[18:20]) for r in trips if r[0]==i)
        print(info,"cuts",dict(cuts),"missed",dict(missed))


if __name__=="__main__":
    main()
