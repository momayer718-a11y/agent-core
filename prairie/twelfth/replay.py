"""Check the two-path examples by moving symbols down five explicit queues."""
from collections import Counter, defaultdict
from tables import read


def nums(r, names):
    return tuple(int(r[k]) for k in names.split())


def loop(m, v=None, turn=None, z=None):
    mode,n,w,a,c,h=m
    delays=[a-1,a+1] if not mode else [a+mode]*2
    x=[(w>>j)&1 for j in range(n)]
    if z is None:
        # Stocks from maximum cumulative net influx, independent of the closed form.
        stocks=[]
        for d in delays:
            stocks.append(max(sum(x[(u-d)%n]-x[(u-a)%n] for u in range(-k,0)) for k in range(n)))
        pipes=[tuple(x[j%n] for j in range(-d,0)) for d in [a]+delays*2]
        z=(0,0,False,0,tuple(stocks*2),tuple(pipes))
        clock=n
    else:
        clock=len(v)
        v=list(map(int,v))
    states=[]; log=[]; lookup={}
    for t in range(16385):
        if z in lookup:
            return states,log,lookup[z]
        if t==16384:
            return states,log,t
        lookup[z]=t;states.append(z)
        tick,jobs,busy,g,stocks,pipes=z
        supply=jobs+x[tick%n]
        hit=min(supply,1-int(busy))
        left,right=(hit,x[tick%n]) if turn is None else (v[(turn+t)%clock],hit)
        ask=pipes[0][0]
        arrivals=[line[0] for line in pipes[1:]]
        after=[]; sent=[]; loss=[]
        for i,raw in enumerate(arrivals):
            opened=g<h if i<2 else g>-h
            pieces=stocks[i]+raw*opened
            moved=min(pieces,ask)
            tail=pieces-moved
            sent.append(moved);loss.append(max(0,tail-c))
            after.append(min(c,tail))
        limit=min(h,max(-h,g+sum(loss[:2])-sum(loss[2:])))
        words=[hit,left,left,right,right]
        pipes=tuple(line[1:]+(b,) for line,b in zip(pipes,words))
        z=((tick+1)%clock,supply-hit,any(sent),limit,tuple(after),pipes)
        compact=lambda parts:"".join(map(str,parts))
        log.append((t,jobs,int(busy),g,compact(stocks),x[tick%n],hit,ask,left,right,
                    compact(arrivals),compact(sent),compact(loss),limit))


def run(full=False):
    def cold(m):
        if m not in cache:cache[m]=loop(m)
        return cache[m]

    def test(m,v,j):
        mode,n,w,a,c,h=m
        frames,hist,k=cold(m)
        p=len(hist)-k
        y="".join(str(z[6]) for z in hist[k:])
        assert len(v)==p
        def state(t,flip):
            t%=p
            tick,back,busy,pos,q,pipes=frames[k+t]
            assert tick==(k+t)%n and pos==-h and q[2:]==(0,0)
            peer=tuple(tuple(int(v[(t+i)%p]) for i in range(-len(line),0)) for line in pipes[3:])
            if flip:
                return ((k+t)%p,back,busy,-pos,q[2:]+q[:2],pipes[:1]+peer+pipes[1:3])
            return ((k+t)%p,back,busy,pos,q,pipes[:3]+peer)
        frames2,tape,b=loop(m,v,j,state(j,False))
        size=len(tape)-b
        if not size:return 4,b,size,tape
        grade=3
        if all(z[3]==h and z[11]=="00"+str(z[7])*2 for z in tape[b:]):
            grade=int(frames2[b]!=state(j+b,True))
        if all(z[3]==-h and z[11]==str(z[7])*2+"00" for z in tape[b:]):grade=2
        if y==v:assert grade==2
        return grade,b,size,tape

    cache={}
    motion=defaultdict(list)
    for z in read("motion"):
        motion[z["label"]].append(tuple(list(z.values())[1:]))
    for z in read("starts")+read("witness"):
        m=nums(z,"mode n word a cap h")
        label=z["label"]
        states,hist,k=cold(m)
        assert nums(z,"pre period")== (k,len(hist)-k)
        if "v" in z:
            assert z["y"]=="".join(str(u[6]) for u in hist[k:])
            grade,pre,size,hist=test(m,z["v"],int(z["j"]))
            assert (grade,pre,size)==nums(z,"result pre2 period2")
        assert motion.pop(label)==[tuple(map(str,u)) for u in hist[:128]]
    assert not motion
    stress=read("stress")
    checked=0
    for z in stress:
        m=nums(z,"mode n word a cap h")
        counts=Counter(test(m,z["v"],j)[0] for j in range(int(z["period"])))
        checked+=sum(counts.values())
        assert tuple(counts[k] for k in range(5))==nums(z,"mirror phase wrong mixed unknown")
    print("Explicit pipes agree on every saved motion and",checked,"stress cases.",flush=True)
    if full:
        tested=cold_starts=winners=0
        for a,b in zip(read("tracks"),read("cycles"),strict=True):
            if a["rank"]!="1":continue
            winners+=1
            m=nums(a,"mode n word a cap h")
            assert m==nums(b,"mode n word a cap h")
            mode,n,w,d,c,h=m
            assert mode==0
            cache.clear()
            for turn in range(n):
                mw=(w>>turn | w<<(n-turn)) & ((1<<n)-1)
                states,log,k=cold((mode,n,mw,d,c,h))
                assert len(log)>k and all(r[3]==-h and r[11]==str(r[7])*2+"00" for r in log[k:])
                cold_starts+=1
            states,log,k=cold(m)
            y=b["y"]
            assert k==int(b["pre"]) and y=="".join(str(r[6]) for r in log[k:])
            for r in range(len(y)):
                v=y[r:]+y[:r]
                for j in range(len(y)):
                    assert test(m,v,j)[0]==(2 if v==y else 0)
                    tested+=1
        print("Independent check of strict devices, cold starts, exchanges",winners,cold_starts,tested)
        assert (winners,tested)==(628,73051)


if __name__=="__main__":
    run()
