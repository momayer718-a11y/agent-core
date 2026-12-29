"""Reconstruct experiments 3 and 4 from paired sides and absolute expiry dates.
No import from the simulators. For the grid, work backwards from eligible hits.
"""
from random import Random
from collections import Counter
from replay import Rows, moves, entry


def setup(seed,n,h):
    gen = Random(seed)
    f = moves(n,gen.getrandbits(n*n))[0]
    left = entry(gen.randrange(4*n*n),n)
    g,k = moves(n,gen.getrandbits(n*n))
    right = entry(gen.randrange(4*n*n),n)
    horiz = {(x,(x+1)%n):x for x in range(n)}
    horiz.update({(v,u):x for (u,v),x in horiz.items()})
    return (n,h,f,g,k,horiz),(left,right)


def orbit(f,z):
    trail = [z]
    while f[trail[-1]]!=z:
        trail.append(f[trail[-1]])
    return trail


def identify(board,z,bound):
    n,h,f,g,k,horiz = board
    a,b = z
    until = [-1]*n
    crossed,seen = set(),set()
    for t in range(bound):
        x = t%n
        key = x,a,b,tuple(max(0,e-t+1) for e in until)
        if key in seen:
            return (0,-1,int(bool(crossed)),-1,-1),None
        seen.add(key)
        if until[x]>=t:
            if b[1]==(x+3)%n:
                left = {v for u,v in orbit(f,a)}
                right = {v for u,v in orbit(g,b)}
                return (t+1,x,int(x not in crossed),int(right.isdisjoint((x,(x+1)%n))),
                        int(left.isdisjoint(right))),(a,b,key[-1])
            crossed.add(x)
        a,b = f[a],g[b]
        for pair in (a,b):
            if pair in horiz:
                until[horiz[pair]] = t+h
    return (-1,-1,int(bool(crossed)),-1,-1),None


def trace(board,contact,edge,policy,bound,short=False,off=False):
    n,h,f,g,k,horiz = board
    a,b,timers = contact
    expiry = [v-1 for v in timers]
    hit_again = first_gap = 0
    seen = {}
    full = (1<<n)-1
    # Last drop-out suffices to test whether the recurring segment has gaps.
    last_gap = 0
    for j in range(bound):
        x = (edge+j)%n
        turn = b[1]==(x+3)%n and expiry[x]>=j
        if not j:
            assert turn
            turn = policy not in (1,2)
        elif j==1 and policy==2:
            turn = not turn
        elif policy==5 or policy==4 and x==edge:
            turn = False
        if j and x==edge and turn and not hit_again:
            hit_again = j+1
        a,b = f[a],(k[b] if turn else g[b])
        if a in horiz and not (j and off):
            expiry[horiz[a]] = j+h
        if b in horiz and (policy!=3 or horiz[b]!=edge):
            expiry[horiz[b]] = j+h
        if expiry[edge]<=j:
            if short:
                return j+1
            last_gap = j+1
            first_gap = first_gap or last_gap
        timers = tuple(e-j if e>j else 0 for e in expiry)
        if not short:
            for c,v in enumerate(timers):
                if not v:
                    full &= ~(1<<c)
        if j==0 and policy==2:
            continue
        key = x,a,b,timers
        if key in seen:
            if short:
                return 0
            prefix = seen[key]
            return (int(not first_gap),int(last_gap<=prefix),full,prefix,j+1-prefix,first_gap,hit_again)
        seen[key] = j+1
    return -1 if short else (-1,-1,-1,-1,0,first_gap,hit_again)


def tables(seed,bound):
    group = (seed-270000)//16384
    scene,start = setup(seed,(6,6,8,8)[group],(8,16,12,24)[group])
    label,state = identify(scene,start,bound)
    if state is None:
        return (seed,*label,-1,-1,-1,-1,-1),None
    x = label[1]
    info = [trace(scene,state,x,i,bound) for i in range(6)]
    yes,end,unknown = [sum(2**i for i,v in enumerate(info) if v[k]==flag)
                       for k,flag in ((0,1),(1,1),(0,-1))]
    cost = gain = -1
    if unknown&3==0:
        a,b = [v[2] & ~(2**x) for v in info[:2]]
        cost,gain = (b & ~a).bit_count(),(a & ~b).bit_count()
    return (seed,*label,yes,end,unknown,cost,gain),[v for item in info for v in item[3:]]


def dry_start():
    records = [Rows(n+".csv") for n in ("trial","drum","audit")]
    for seed in range(270000,335536):
        data,extra = tables(seed,4096)
        records[0].check(*data)
        if extra:
            records[1].check(seed,*extra)
        if data[1]<0 or data[1]>0 and data[8]>0:
            updated,new = tables(seed,65536)
            records[2].check(seed,data[1],*updated[1:],*(new or [-1]*24))
        if (seed-270000+1)%16384==0:
            print("through",seed,flush=True)
    for stream in records:
        stream.done()


def reverse(board):
    n,h,f,g,_,horiz = board
    events = {}
    # For each possible time and probe, go back from the four incoming sides.
    for z in range(144):
        b = entry(z,6)
        route = orbit(g,b)
        cells = {v for u,v in route}
        for t in range(78):
            x = t%6
            if b[1]==(x+3)%6 and cells.isdisjoint((x,(x+1)%6)):
                events.setdefault(t,[]).append(z)
            b = g[b]
    for a in range(144):
        heavy = entry(a,6)
        period = len(orbit(f,heavy))
        first = {}
        u = heavy
        for t in range(1,period+1):
            u = f[u]
            if u in horiz:
                x = horiz[u]
                first.setdefault(x,t+(x-t)%6)
        found = {}
        for x,t in first.items():
            for b in events.get(t,[]):
                label,state = identify(board,(heavy,entry(b,6)),t+1)
                if label[:4]==(t+1,x,1,1):
                    assert b not in found
                    found[b] = (label,state)
        for b in sorted(found):
            yield a,b,period,*found[b]


def test(board,state,x,off):
    r = [trace(board,state,x,i,32768,True,off) for i in range(6)]
    return (sum(2**i for i,v in enumerate(r) if not v),sum(2**i for i,v in enumerate(r) if v<0),*r)


def grid():
    rows,extra = Rows("chain.csv"),Rows("echo.csv")
    for seed in range(340000,340512):
        board,_ = setup(seed,6,16)
        c = Counter()
        for a,b,p,(t,x,_,_,sep),state in reverse(board):
            stats = (63,0,0,0,0,0,0,0) if p<=16 else test(board,state,x,False)
            yes,u = stats[:2]
            win = yes&3==1 and not (u&3)
            lose = yes&3==2 and not (u&3)
            one = yes&15==1 and not (u&15)
            both = yes==1 and u==0
            off = test(board,state,x,True) if both else (-2,)*8
            alone = off[:2]==(1,0)
            if win or lose or u:
                extra.check(seed,a,b,t,x,sep,*stats,*off)
            flags = [True,sep,p<=16,sep and p<=16,yes&1,win,lose,one,both,sep and one,sep and both,
                     u>0,alone,sep and alone,off[1]>0]
            c.update(idx for idx,q in enumerate(flags) if q)
        rows.check(seed,20736-c[0],*(c[i] for i in range(15)))
        if (seed+1-340000)%128==0:
            print("through",seed,flush=True)
    rows.done()
    extra.done()


if __name__=="__main__":
    dry_start()
    grid()
