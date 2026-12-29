"""A moving probe and two independent trajectories, initially on dry ground."""
from collections import Counter
from functools import cache
from random import Random
from world import emit, make_table

GROUPS = [(6,8),(6,16),(8,12),(8,24)]
FIRST,COUNT,BOUND = 270000,16384,4096
POLICIES = ("normal","omit","delay","dry","mute","once")
LOGS = "seed step edge first far separate live ever unknown cost gain"
DETAIL = "seed " + " ".join(k+"_"+j for k in POLICIES for j in ("prefix","period","dry","later"))


@cache
def lattice(n):
    return make_table(n)


def nexts(n,board):
    # Row coating can be ignored outside row zero and on vertical bonds.
    def convert(z,y):
        u,v = z//4,y//4
        if u>=n or v>=n:
            return y,-1
        return y,(u if (u+1)%n==v else v)
    return [convert(z,m[(board>>(z//4))&1]) for z,m in enumerate(lattice(n))]


def build(seed):
    n,h = GROUPS[(seed-FIRST)//COUNT]
    rnd = Random(seed)
    m,a,b,c = rnd.getrandbits(n*n),rnd.randrange(4*n*n),rnd.getrandbits(n*n),rnd.randrange(4*n*n)
    left,light,bend = nexts(n,m),nexts(n,b),nexts(n,~b)
    scene = (n,h,left,light,bend)
    return scene,(0,a,c,(0,)*n)


def visited(z,road):
    start = z
    cells = set()
    while True:
        cells.add(z//4)
        z = road[z][0]
        if z==start:
            return cells


def update(scene,state,j=0,focus=-1,mode="normal"):
    x,a,b,q = state
    n,h,heavy,plain,kick = scene
    hit = bool(q[x] and b//4==(x+3)%n)
    if mode=="omit" and j==0 or mode=="delay" and j<2:
        hit = not hit
    if j and (mode=="mute" and x==focus or mode=="once"):
        hit = False
    u,i = heavy[a]
    v,k = (kick if hit else plain)[b]
    w = [r-1 if r else 0 for r in q]
    if i>=0:
        w[i] = h
    if k>=0 and (mode!="dry" or k!=focus):
        w[k] = h
    return ((x+1)%n,u,v,tuple(w)),(hit,i,k)


def select(scene,start,bound=BOUND):
    n,h,heavy,light,_ = scene
    passed,seen = set(),set()
    state = start
    for step in range(1,bound+1):
        x,a,b,q = state
        if state in seen:
            return (0,-1,int(bool(passed)),-1,-1),None
        seen.add(state)
        if q[x]:
            if b//4==(x+3)%n:
                route = visited(b,light)
                far = not route.intersection((x,(x+1)%n))
                separate = not route.intersection(visited(a,heavy))
                return (step,x,int(x not in passed),int(far),int(separate)),state
            passed.add(x)
        state,_ = update(scene,state)
    return (-1,-1,int(bool(passed)),-1,-1),None


def follow(scene,state,mode,bound=BOUND,trace=False):
    target = state[0]
    visits,frames = {},[]
    dry = later = 0
    always = (1<<scene[0])-1
    for j in range(bound):
        state,(hit,i,k) = update(scene,state,j,target,mode)
        x,a,b,q = state
        if j and hit and x==(target+1)%scene[0] and not later:
            later = j+1
        if not q[target] and not dry:
            dry = j+1
        mask = 0
        for col,t in enumerate(q):
            if t:
                mask |= 1<<col
        always &= mask
        frames.append((mask,state,hit,i,k) if trace else mask)
        if j==0 and mode=="delay":
            continue
        if state in visits:
            cut = visits[state]
            period = len(frames)-cut
            ever = all((v[0] if trace else v)&(1<<target) for v in frames[cut:])
            return (int(not dry),int(ever),always,cut,period,dry,later),frames if trace else None
        visits[state] = len(frames)
    return (-1,-1,-1,-1,0,dry,later),frames if trace else None


def compute(seed):
    scene,start = build(seed)
    index,state = select(scene,start)
    if not state:
        return (seed,*index,-1,-1,-1,-1,-1),None
    metric = [follow(scene,state,mode)[0] for mode in POLICIES]
    live = sum(1<<i for i,m in enumerate(metric) if m[0]==1)
    ever = sum(1<<i for i,m in enumerate(metric) if m[1]==1)
    unknown = sum(1<<i for i,m in enumerate(metric) if m[0]<0)
    cost = gain = -1
    if not unknown&3:
        regular,omitted = metric[0][2],metric[1][2]
        cost = (omitted & ~regular & ~(1<<state[0])).bit_count()
        gain = (regular & ~omitted & ~(1<<state[0])).bit_count()
    detail = (seed,*(x for m in metric for x in m[3:]))
    return (seed,*index,live,ever,unknown,cost,gain),detail


def main():
    data,extra = [],[]
    for group,params in enumerate(GROUPS):
        c = Counter()
        for seed in range(FIRST+group*COUNT,FIRST+(group+1)*COUNT):
            r,e = compute(seed)
            data.append(r)
            _,step,edge,first,far,separate,live,ever,unknown,cost,gain = r
            if step<=0:
                c["censored" if step<0 else "never_hit" if first else "never_wet"]+=1
                continue
            extra.append(e)
            c["hit"]+=1
            c["uncertain"]+=bool(unknown)
            c["first"]+=first
            c["far"]+=far
            c["primary"]+=first and far
            c["apart"]+=first and far and separate
            c["recovered"]+=bool(ever&1 and not live&1)
            if not unknown&3:
                c["gain"]+=live&3==1
                c["loss"]+=live&3==2
            if first and far and not unknown:
                c["maintained"]+=live&1
                c["effect"]+=live&3==1
                c["strict"]+=live&15==1
                c["further"]+=live&31==1
                if live&15==1:
                    c["mask"+str(live)]+=1
                    c["disjoint"]+=separate
        print(params,c,flush=True)
    emit("trial.csv",LOGS,data)
    emit("drum.csv",DETAIL,extra)


if __name__=='__main__':
    main()
