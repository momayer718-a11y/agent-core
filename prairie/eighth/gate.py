"""Upper bound from the first-return map of the six horizontal edges."""
from collections import Counter
from functools import cache
from itertools import permutations, product
from world import CAP, emit

PORTS = range(6)


def source(p,i):
    return (i + (i%2 != p))%6


def swap_start(p,i):
    return (i + (-1 if i%2==p else 1))%6


def swap_end(p,i):
    return (i + (1 if i%2==p else -1))%6


def lower(p,f):
    # Exit i lies at the end opposite the start; a return of four ticks
    # contains only one horizontal move away from the monitored row.
    return tuple(2 if (source(p^1,i)-source(p,f[i]))%6==3 else 1 for i in PORTS)


def avoids(f,edge):
    i=edge
    for _ in PORTS:
        if i not in (2,3,4):
            return False
        i=f[i]
        if i==edge:
            return True
    raise ValueError(f)


def run(p, edge, f, k, rule, life=16):
    # On exit, "ask" is the only unresolved length that can affect this prefix.
    # Tick zero is the first hit. Before a horizontal move there is either a
    # read at the starting point (p=1) or, initially, one at its end (p=0).
    t, z, q, count = 0, edge, (life,0,0,0,0,0), 0
    if p==0:
        j = edge if rule=="miss" else swap_end(p,edge)
        if not k[j]:
            return j,-1,-1
        t = 4*k[j]-1
        if t>=life:
            return -1,life,0
        q = (life-t,0,0,0,0,0)
        z = f[j]
    seen = {}
    while t<CAP:
        phase = t%6
        key = (phase,z,q)
        if t or rule=="normal":
            if key in seen:
                return -1,0,count-seen[key]
            seen[key] = count
        hit = q[phase] and source(p,z)==(phase+3)%6
        if (rule=="miss" and t==0) or (rule=="mute" and t and not phase):
            hit = False
        a = swap_start(p,z) if hit else z
        next_phase = (phase+1)%6
        after = (life if a==next_phase else q[next_phase]-1)>0
        end_hit = after and source(p^1,a)==(next_phase+3)%6
        if rule=="mute" and next_phase==0:
            end_hit=False
        count += int(bool(hit) and not phase) + int(end_hit and not next_phase)
        j = swap_end(p,a) if end_hit else a
        if not k[j]:
            return j,-1,-1
        dt = 4*k[j]
        remaining = life+1 if a==0 else q[0]
        if remaining<=dt:
            return -1,t+remaining,0
        q = tuple(max(0,(life+1 if i==a else q[i])-dt) for i in PORTS)
        t,z = t+dt,f[j]
    return -1,-1,0


@cache
def ways(floors,room,cut):
    if not floors:
        return int(room>=0)
    return sum(ways(floors[1:],room-a,cut)
               for a in range(floors[0],min(room,cut)+1))


def complete(k,low,cut):
    unused = tuple(sorted(low[j] for j in PORTS if not k[j]))
    return ways(unused,18-sum(k),cut)


def expand(k,low,cut):
    z = k.copy()
    def choose(i,left):
        if left < 0:
            return
        if i==6:
            yield tuple(z)
            return
        if k[i]:
            yield from choose(i+1,left-z[i])
        else:
            for j in range(low[i],min(left,cut)+1):
                z[i]=j
                yield from choose(i+1,left-j)
    yield from choose(0,18)


FIELDS = "tables gap quiet uses both unknown classes"


def examine(p,edge,f,life,keep):
    low = lower(p,f)
    cut = 1+life//4
    k = [0]*6
    c = Counter()
    def node():
        w = complete(k,low,cut)
        if not w:
            return
        j,d,h = run(p,edge,f,k,"normal",life)
        b = a = -2
        if j<0 and h>0:
            j,a,_ = run(p,edge,f,k,"miss",life)
            if j<0:
                j,b,_ = run(p,edge,f,k,"mute",life)
        if j>=0:
            assert not k[j]
            for step in range(low[j],cut+1):
                k[j]=step
                node()
            k[j]=0
            return
        c["tables"]+=w
        c["classes"]+=1
        c["gap"]+=w*(d>0)
        c["quiet"]+=w*(d==h==0)
        c["uses"]+=w*(h>0)
        c["unknown"]+=w*(-1 in (d,a,b))
        if a>0 and b>0:
            c["both"]+=w
            if len(keep)<64:
                keep.extend((p,edge,f,x) for x in expand(k,low,cut))
    node()
    assert c["tables"]==complete(k,low,cut)
    if len(keep)>64:
        keep.sort()
        del keep[64:]
    return c


def digits(f):
    return ''.join(map(str,f))


def sweep(life=16):
    kept, summary, rows = [], Counter(), []
    for p,edge in product(range(2),[2,3]):
        for f in permutations(PORTS):
            if not avoids(f,edge):
                continue
            nxt = []
            c = examine(p,edge,f,life,nxt)
            kept = sorted(kept+nxt)[:64]
            summary.update(c)
            rows.append((p,edge,digits(f),*(c[k] for k in FIELDS.split())))
    print("life",life,len(rows),"rows",summary,flush=True)
    return rows,kept


if __name__=="__main__":
    rows,kept=sweep()
    emit("gate.csv","parity entry next "+FIELDS,rows)
    emit("trial.csv","parity entry next length",
         [(p,e,digits(f),digits(k)) for p,e,f,k in kept])
