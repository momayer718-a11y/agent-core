"""Study five. Fit no cutoff or ordering to the workings of the loaded graphs."""
from pathlib import Path
from collections import Counter
from itertools import groupby
from fractions import Fraction
import csv
from wheels import advance, distance, graph, publish, sys
from fan import stage, tied
from impact import series

CATEGORIES = ("neighbor","other","elsewhere","earlier","together","none")


def tail(g, frame):
    """A rigorous, conservative no-further-event certificate for the external control."""
    j, last = frame
    t,x,v,q,recv,live = last
    n = len(g)
    active = [set(s) for s in live]
    # With no more local work all remaining wheels follow a fixed linear exchange P.
    while True:
        room = [j*q - abs(x[i]-x[k])*16 for i,z in enumerate(active) for k in z]
        if not room or min(room) >= 32*n*n*(n-1)*(max(v)-min(v)):
            return "proved",t
        if t==2048:
            return "open",t
        x,v,q = advance(g,x,v,q)
        t+=1
        for i,s in enumerate(active):
            s.difference_update([k for k in s if 16*abs(x[i]-x[k])>j*q])
            if len(s)==1:
                return "later",t


def margin(log, j, end):
    """Exact bounds for every comparison up to and including the next decision."""
    n=len(log[0][1])
    alive = [tuple(k for k in range(n) if k!=i) for i in range(n)]
    lo,hi = Fraction(0),None
    for t,x,v,q,loads,left in log[:end]:
        for i,s in enumerate(alive):
            for k in s:
                d = Fraction(abs(x[i]-x[k]),q)
                if d <= Fraction(j,16):
                    lo = max(lo,d)
                else:
                    hi = min(hi,d) if hi is not None else d
        alive = left
    assert lo<=Fraction(j,16) and (hi is None or hi>Fraction(j,16))
    return lo,hi


def example_check(g, a, j, s, u, b, c, e, info, ctrl, time):
    # If exactly the first sender is paid by an external source, the
    # no-other-shipment control is the same trajectory through the window.
    answer,split,record=info
    base,zero,old=ctrl
    assert not zero and sum(i>=0 for i,t in base)==1
    assert base[s]==answer[s] and base[s][0]==u and base[b]==(-1,0)
    assert 0<split[c,e]<=time and answer[b][1]==time
    assert c in old[-1][-1][b] and e in old[-1][-1][b]
    assert all(i in record[split[c,e]-2][-1][b] for i in (c,e))
    a1,a2=margin(record,j,time)
    b1,b2=margin(old,j,time)
    lo=max(a1,b1)
    hi=min(v for v in (a2,b2) if v is not None)
    constant = lo<=Fraction(64*j-1,1024) and hi>Fraction(64*j+1,1024)
    cert,until=tail(g,(j,old[-1]))
    # Subtract the same one-time velocity from *every* wheel. This leaves
    # the relative displacements unchanged. Check all subsequent comparisons.
    k=answer[s][1]
    t,x,v,q,loads,left = old[k-1]
    assert loads==(u,)
    n=len(g)
    z=(tuple(2*n*r for r in x),tuple(2*n*r-v[u] for r in v),q*2*n)
    assert min(z[1])>0 and sum(z[1])==n*(2*sum(v)-v[u])
    for t,x,v,q,loads,left in old[k:]:
        assert not loads
        xx,vv,qq = z = advance(g,*z)
        assert all((xx[i]-xx[0])*q==(x[i]-x[0])*qq for i in range(n))
    return cert,until,int(constant),str(lo),str(hi)


def run(folder):
    entries = [list(map(int,z)) for z in list(csv.reader((folder/"eligible.csv").read_text().splitlines()))[1:]]
    trials = [["mask","a","j","s","u","first_time","b","c","d","split",
               "next_time","next_senders","recipient","status","control","proof_tick","stable",
               "closed_lower","open_upper"]]
    samples = {}
    counts = Counter()
    traces = {}
    for (m,a,j),codes in groupby(entries,key=lambda r:tuple(r[:3])):
        g=graph(9,m)
        rows=list(codes)
        pairs=[(z[7],z[8]) for z in rows]
        control=stage(g,a,j,pairs,coupled=False,trace=True)
        info=stage(g,a,j,pairs,trace=True)
        ans,split,rec=info
        events=sorted((time,i,dest) for i,(dest,time) in enumerate(ans) if dest>=0)
        for _,_,_,s,u,k,b,c,e in rows:
            assert events[0]==(k,s,u)
            assert control[0][s]==(u,k) and sum(i>=0 for i,t in control[0])==1
            assert len({a,s,u,b,c,e})==6 and u in g[s]
            assert all(distance(g,b)[i]>=2 for i in (a,s,u))
            assert c in g[b] and e not in g[b] and len(g[c])==len(g[e])
            assert tuple(sorted((c,e))) in tied(9,series(g,a,9))
            assert c in control[-1][-1][-1][b] and e in control[-1][-1][-1][b]
            time=events[1][0] if len(events)>1 else 0
            nxt=sorted(i for t,i,dest in events if t==time)
            assert not time or time>k
            if not time:
                status="none"
            elif b not in nxt:
                status="earlier"
            elif len(nxt)>1:
                status="together"
            elif ans[b][0]==c:
                status="neighbor"
            elif ans[b][0]==e:
                status="other"
            else:
                status="elsewhere"
            check = ["","","","",""]
            if status in ("neighbor","other"):
                check=example_check(g,a,j,s,u,b,c,e,info,control,time)
                cert,until,stable,lo,hi=check
                if cert=="proved":
                    counts[status,"proved"]+=1
                if stable:
                    counts[status,"stable"]+=1
                if cert=="proved" and stable:
                    counts[status,"both"]+=1
                    if status not in samples:
                        samples[status]=[m,a,j,s,u,k,b,c,e,split[c,e],time,ans[b][0],lo,hi]
                        traces[status]=(info,control)
            counts[status,"all"]+=1
            trials.append([m,a,j,s,u,k,b,c,e,split.get((c,e),0),time," ".join(map(str,nxt)),
                           ans[b][0],status,*check])
    totals=[["outcome","pairs","proved","stable","both"]]
    cases=[["result","mask","a","j","s","u","first_time","b","c","d","split","second_time",
            "recipient","closed_lower","open_upper"]]
    detail=[["result","local","tick","sender","to","live_before","live_after","den",
             *["x"+str(i) for i in range(9)],*["v"+str(i) for i in range(9)]]]
    for status in CATEGORIES:
        totals.append([status,*(counts[status,k] for k in ("all","proved","stable","both"))])
        if status in samples:
            example = samples[status]
            cases.append([status,*example])
            b = example[6]
            for local,(decisions,_,log) in zip((1,0),traces[status]):
                before = tuple(i for i in range(9) if i!=b)
                for t,x,v,q,loads,active in log:
                    sent=sorted((i,u) for i,(u,time) in enumerate(decisions) if time==t and u>=0)
                    detail.append([status,local,t," ".join(str(i) for i,u in sent),
                                   " ".join(str(u) for i,u in sent)," ".join(map(str,before)),
                                   " ".join(map(str,active[b])),q,*x,*v])
                    before=active[b]
    assert len(trials)==1+sum(row[1] for row in totals[1:])
    return {"outcomes.csv":trials, "held_counts.csv":totals,"held_cases.csv":cases,"held_ticks.csv":detail}


if __name__=="__main__":
    publish(run(Path(sys.argv[1])),sys.argv[2])
