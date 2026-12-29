"""Two dry starts. The heavy cart moves once more at first contact, then leaves forever."""
from collections import Counter
from world import CAP, board, canonical, emit, starts, update

SEEDS = range(350000,354096)
LIVES = (16,20)
BASE = "eligible kept uses strong every unknown"
OUT = "prefix period hits miss mute dry one stop ban"
DETAIL = "life seed heavy light hit target apart ring " + OUT


def travel(roads, state, target, life, last=-1, rule="normal"):
    # Only the index of the heavy cart's final crossing is needed.
    plain,flip=roads
    x,b,q=state
    seq,seen=[],{}
    for t in range(CAP):
        hit=q[x]>0 and b//4==(x+3)%6
        if rule=='miss' and not t or x==target and (rule=='stop' or t and rule=='mute'):
            hit=False
        if rule=="normal":
            seq.append(((x,b,q),int(hit and x==target)))
        b,k=(flip if hit else plain)[b]
        if rule=="dry" and k==target:
            k=-1
        q=update(q,last if not t else -1,k,life)
        if not q[target]:
            return t+1,-1,()
        x=(x+1)%6
        key=x,b,q
        if key in seen:
            i=seen[key]
            return 0,i,seq[i:]
        seen[key]=t+1
    return -1,-1,()


def assess(tables, initial, life):
    x,a,b,q=initial
    target=x
    assert q[x] and b//4==(x+3)%6
    last=tables[0][a][1]
    state=(x,b,q)
    roads=tables[1:]
    gap,prefix,tail=travel(roads,state,target,life,last)
    hits=[s for s,h in tail if h]
    values=Counter(eligible=1,kept=gap==0,uses=bool(hits),unknown=gap<0)
    details=[prefix,len(tail),len(hits)]
    if hits:
        tests=[travel(roads,state,target,life,last,rule)[0] for rule in ("miss","mute","dry")]
        details.extend(tests)
        values['unknown']=int(-1 in tests)
        if min(tests)>0:
            values['strong']=1
            controls=[[travel(roads,s,target,life,-1,rule)[0]
                       for s in hits] for rule in ("miss","stop","dry")]
            minima=list(map(min,controls))
            values['every']=min(minima)>0
            values['unknown']=int(-1 in minima)
            details.extend(minima)
    details.extend([-2]*(9-len(details)))
    cycle=canonical([s for s,h in tail]) if hits else ()
    return values,cycle,details


def scan():
    allseeds,active=[],[]
    for life in LIVES:
        total=Counter()
        rings={}
        for seed in SEEDS:
            tables=board(seed)
            counts={(early,apart):Counter() for early in range(2) for apart in range(2)}
            for key,initial in starts(tables,life=life):
                a,b,j,x,apart=key
                assert j>=2
                values,cycle,detail=assess(tables,initial,life)
                counts[int(j==2),apart].update(values)
                if cycle or values['unknown']:
                    i=rings.setdefault((seed,x,cycle),len(rings)+1) if cycle else 0
                    active.append((life,seed,*key,i,*detail))
            for (early,apart),c in counts.items():
                allseeds.append((life,seed,early,apart,*(c[k] for k in BASE.split())))
                total.update(c)
            if (seed+1-SEEDS.start)%512==0:
                print(life,seed+1-SEEDS.start,total,'rings',len(rings),flush=True)
    emit('twins.csv','life seed early apart '+BASE,allseeds)
    emit('visit.csv',DETAIL,active)


if __name__=="__main__":
    scan()
