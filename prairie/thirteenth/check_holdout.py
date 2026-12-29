"""Second implementation. Reconstruct admissions for every slack by moving the two lowest records."""
from pathlib import Path
from collections import Counter
from itertools import combinations
from math import prod
import csv
import sys
from check_opening import profile, adj, verify_state


def rebuild(m,a,jobs):
    n=9
    es=adj(n,m)
    x,u,q=[0]*n,[int(i==a) for i in range(n)],2
    peaks=[[49 if k==i else 0 for k in range(n)] for i in range(n)]
    through=[0]*n
    for t in range(1,129):
        x=[w+v for w,v in zip(x,u)]
        v=[z*n for z in u]
        for b,c in es:
            v[b]+=u[c]-u[b]
            v[c]+=u[b]-u[c]
        touched=set()
        for b in range(n):
            for c in range(b):
                level=(abs(x[b]-x[c])*16-1)//q
                if level>peaks[b][c]:
                    peaks[b][c]=peaks[c][b]=min(48,level)
                    touched.update((b,c))
        for b in touched:
            least,next_low=sorted(peaks[b])[:2]
            for j in range(max(through[b],least)+1,next_low+1):
                jobs[j].append((b,peaks[b].index(least),t))
            through[b]=next_low
        q*=n
        u,x=v,[i*n for i in x]
    return peaks


def check_population(folder):
    def get(file):
        return list(csv.reader((folder/file).read_text().splitlines()))[1:]
    sources=get("fresh.csv")
    roots=get("screens.csv")
    assert len(sources)==len(roots)==12553
    universe=[]
    for row,screen in zip(sources,roots,strict=True):
        n,m,a,tied,outside,part=map(int,row)
        assert n==9 and m>23205933248 and screen[:2]==row[1:3]
        assert profile(n,m,a)[:2]==(tied,outside)
        adjset=[set() for _ in range(n)]
        for i,h in adj(n,m):
            adjset[i].add(h)
            adjset[h].add(i)
        jobs=[[] for _ in range(49)]
        cut=rebuild(m,a,jobs)
        report=[0]*10
        for j,flow in enumerate(jobs[1:],1):
            if len(flow)!=1:
                report[int(bool(flow))]+=1
                continue
            s,u,t=flow[0]
            if a in (s,u):
                report[2]+=1
                continue
            if s not in adjset[u]:
                report[3]+=1
                continue
            report[4]+=1
            far=set(range(n))-{s,u,a}-adjset[s]-adjset[u]-adjset[a]
            report[5]+=bool(far)
            possible=set()
            screened=[]
            for z,(i,h) in enumerate(combinations(range(n),2)):
                if not(outside>>z&1) or i in (a,s,u) or h in (a,s,u) or len(adjset[i])!=len(adjset[h]):
                    continue
                for b in far.intersection(adjset[i]^adjset[h])-{i,h}:
                    possible.add(b)
                    if max(cut[b][i],cut[b][h])<j:
                        c,d=(i,h) if b in adjset[i] else (h,i)
                        screened.append([m,a,j,s,u,t,b,c,d])
            report[6]+=bool(possible)
            report[7]+=bool(screened)
            report[8]+=len(set(z[6] for z in screened))
            report[9]+=len(screened)
            universe.extend(sorted(screened))
        assert list(map(int,screen[2:]))==report,(m,a,report,screen)
    assert universe==[list(map(int,row)) for row in get("eligible.csv")]
    print("Rebuilt all",48*len(sources),"untested layouts using two minima.",len(universe),"eligible.")


def probe(m,a,j,s,b,c,d,loaded,numer,end):
    # Exact edge flux. Track first break of every active wire, with independent slack.
    n=9
    es=adj(n,m)
    alive = [[k for k in range(n) if i!=k] for i in range(n)]
    tagged = []
    q,u,x=2,[int(i==a) for i in range(n)],[0]*n
    for t in range(1,end+1):
        x=[w+v for w,v in zip(x,u)]
        v=[z*n for z in u]
        for f,h in es:
            v[f]+=u[h]-u[f]
            v[h]+=u[f]-u[h]
        shipments=Counter()
        for i in range(n):
            if not alive[i]:
                continue
            lost=[k for k in alive[i] if abs(x[i]-x[k])*1024>numer*q]
            if lost:
                tagged.append((t,i,tuple(lost)))
                for k in lost:
                    alive[i].remove(k)
                if len(alive[i])==1:
                    dest=alive[i].pop()
                    if loaded:
                        shipments[dest]+=1
        mult=prod(r+1 for r in shipments.values())
        q*=n
        x=[r*n*mult for r in x]
        u=[q*mult - (q-r)*(mult//(1+shipments[i])) for i,r in enumerate(v)]
        q*=mult
    # Bound on any future shift after the control record.
    room=[j*q-16*abs(x[i]-x[k]) for i in range(n) for k in alive[i]]
    certified=not room or min(room)>=32*n*n*(n-1)*(max(u)-min(u))
    return tagged,certified


def audit(folder):
    def get(file):
        return list(csv.reader((folder/file).read_text().splitlines()))[1:]
    outcomes=get("outcomes.csv")
    rows=get("eligible.csv")
    counts=Counter()
    for line,obs in zip(rows,outcomes,strict=True):
        assert line==obs[:9]
        m,a,j,s,u,t,b,c,d=map(int,line)
        ans,split=verify_state(9,m,a,j,(c,d),set())
        external,z=verify_state(9,m,a,j,(c,d),{s})
        assert z==0 and external[b]==(-1,0)
        assert [(i,h,k) for i,(h,k) in enumerate(external) if h>=0]==[(s,u,t)]
        nxt=min([k for i,(h,k) in enumerate(ans) if h>=0 and i!=s] or [0])
        send=[i for i,(h,k) in enumerate(ans) if k==nxt and h>=0]
        assert obs[9:13]==[str(split),str(nxt)," ".join(map(str,send)),str(ans[b][0])]
        label=("none" if not nxt else "earlier" if b not in send else "together" if len(send)>1
               else "neighbor" if ans[b][0]==c else "other" if ans[b][0]==d else "elsewhere")
        assert label==obs[13]
        counts[label,0]+=1
        if label not in ("neighbor","other"):
            continue
        robust=True
        for local in (False,True):
            decisions = [probe(m,a,j,s,b,c,d,local,64*j+offset,nxt)[0] for offset in (-1,0,1)]
            robust &= decisions[0]==decisions[1]==decisions[2]
        assert int(robust)==int(obs[16])
        proven=obs[14]=="proved"
        if proven:
            assert probe(m,a,j,s,b,c,d,False,j*64,int(obs[15]))[1]
        counts[label,1]+=proven
        counts[label,2]+=robust
        counts[label,3]+=proven and robust
    assert len(rows)==len(outcomes)==sum(int(r[1]) for r in get("held_counts.csv"))
    for k,*v in get("held_counts.csv"):
        assert [counts[k,i] for i in range(4)]==list(map(int,v))
    print("Independently verified",len(rows),"admissions and all outcomes, slack intervals and bounds.")


if __name__=="__main__":
    folder=Path(__file__).resolve().parent
    if "--full" in sys.argv:
        check_population(folder)
    audit(folder)
