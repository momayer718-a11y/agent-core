"""Exhaustive cart phases on 512 fresh board pairs, plus the named case."""
from collections import Counter
from random import Random
from drum import POLICIES, build, emit, nexts, select, update

SEEDS = range(340000,340512)
BOUND = 32768
PAIRS = 144*144
FIELDS = ("eligible apart short apart_short live won lost first strong apart_first "
          "apart_strong censored off_strong apart_off off_censored").split()
ECHO = "seed heavy light step edge apart live unknown " + " ".join(POLICIES) + (
    " off_live off_unknown " + " ".join("off_"+m for m in POLICIES))


def boards(seed):
    rng = Random(seed)
    m = rng.getrandbits(36)
    rng.randrange(144)
    b = rng.getrandbits(36)
    rng.randrange(144)
    return 6,16,nexts(6,m),nexts(6,b),nexts(6,~b)


def paths(road):
    out = []
    for start in range(144):
        z = start
        wet = there = seen = period = 0
        q = [0]*6
        steps = []
        for j in range(78):
            x = j%6
            if q[x]:
                wet |= 1<<j
            if z//4==(x+3)%6:
                there |= 1<<j
            seen |= 1<<(z//4)
            steps.append((z,tuple(q)))
            z,k = road[z]
            q = [max(0,t-1) for t in q]
            if k>=0:
                q[k] = 16
            if z==start and not period:
                period = j+1
        assert 0<period<=72
        out.append((wet,there,seen,period,steps))
    return out


def candidates(scene):
    # Before the first kick the two independent films combine by pointwise max.
    left,right = paths(scene[2]),paths(scene[3])
    ends = [(1<<x)|(1<<((x+1)%6)) for x in range(6)]
    before = [sum(1<<k for k in range(j%6,j,6)) for j in range(78)]
    for a,(aw,_,av,p,astates) in enumerate(left):
        if not aw:
            continue
        for b,(bw,chance,bv,_,bstates) in enumerate(right):
            t = (aw|bw)&chance
            if not t:
                continue
            j = (t&-t).bit_length()-1
            x = j%6
            if bv&ends[x] or aw&before[j]:
                continue
            v,q = astates[j]
            w,r = bstates[j]
            state = (x,v,w,tuple(map(max,q,r)))
            assert state[-1][x] and not r[x]
            yield a,b,j+1,int(not (av&bv)),p,state


def remove(scene):
    n,h,heavy,plain,kick = scene
    return n,h,[(z,-1) for z,_ in heavy],plain,kick


def until(scene,state,mode,off=False,immediate=False):
    x = state[0]
    stripped = remove(scene) if off else scene
    seen = set()
    for j in range(BOUND):
        active = stripped if j or immediate else scene
        state,_ = update(active,state,j,x,mode)
        if not state[-1][x]:
            return j+1
        if not j and mode=="delay":
            continue
        if state in seen:
            return 0
        seen.add(state)
    return -1


def checks(scene,state,off=False,immediate=False):
    values = [until(scene,state,k,off,immediate) for k in POLICIES]
    yes = sum(1<<i for i,d in enumerate(values) if d==0)
    unknown = sum(1<<i for i,d in enumerate(values) if d<0)
    return yes,unknown,*values


def count(seed):
    scene = boards(seed)
    c = Counter()
    extra = []
    for a,b,step,apart,p,state in candidates(scene):
        c["eligible"] += 1
        c["apart"] += apart
        if p<=16:
            c["short"] += 1
            c["apart_short"] += apart
            c["live"] += 1
            continue
        test = checks(scene,state)
        flag,u = test[:2]
        c["live"] += flag&1
        c["censored"] += bool(u)
        c["won"] += not u&3 and flag&3==1
        c["lost"] += not u&3 and flag&3==2
        first = not u&15 and flag&15==1
        strong = not u and flag==1
        c["first"] += first
        c["apart_first"] += first*apart
        c["strong"] += strong
        c["apart_strong"] += strong*apart
        off = (-2,)*8
        if strong:
            off = checks(scene,state,True)
            alone = not off[1] and off[0]==1
            c["off_strong"] += alone
            c["apart_off"] += alone*apart
            c["off_censored"] += bool(off[1])
        if (flag&3 in (1,2)) or u:
            extra.append((seed,a,b,step,state[0],apart,*test,*off))
    return (seed,PAIRS-c["eligible"],*(c[k] for k in FIELDS)),extra


def triad():
    scene,start = build(293135)
    (t,x,*_),state = select(scene,start)
    assert (t,x)==(45,2)
    print("293135 original / no new heavy after 45 / no new heavy from 45",
          checks(scene,state),checks(scene,state,True),checks(scene,state,True,True))
    off = remove(scene)
    for cut in (-1,0,2,4):
        s = state
        dates = [0]*3
        seen = {}
        for j in range(BOUND):
            s,_ = update(off if j else scene,s,j,cut,"mute")
            for k in range(3):
                if not s[-1][2*k] and not dates[k]:
                    dates[k] = t+j
            if s in seen:
                print("disable after 45",cut,"first dry 0/2/4",dates,
                      "prefix",seen[s],"period",j+1-seen[s])
                break
            seen[s] = j+1
        else:
            raise RuntimeError(cut)


def main():
    rows,extra = [],[]
    triad()
    for k,seed in enumerate(SEEDS,1):
        row,detail = count(seed)
        rows.append(row)
        extra.extend(detail)
        if k%64==0:
            print(k,"boards",len(extra),"contrasts",flush=True)
    emit("chain.csv","seed excluded "+" ".join(FIELDS),rows)
    emit("echo.csv",ECHO,extra)
    for name,col in zip(["excluded",*FIELDS],list(zip(*rows))[1:],strict=True):
        print(name,sum(col),"on",sum(v>0 for v in col),"pairs of boards")


if __name__=="__main__":
    main()
