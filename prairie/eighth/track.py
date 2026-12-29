"""Post hoc description only. Trace the source of observed signals; never change a move."""
from collections import Counter
from proof import get_tables, rows
from world import emit


def recount():
    records=list(rows("visit.csv"))
    selected=next(r for r in records if r["life"]==16 and r["apart"]==1 and r["one"]>0)
    detail=[]
    sample=[]
    for r in records:
        life,k,x=r["life"],r["hit"],r["target"]
        if min(r[j] for j in ('miss','mute','dry'))<=0:
            continue
        old,normal,flip=get_tables(r["seed"])
        a,b=r["heavy"],r["light"]
        h=[-life]*6
        l=[-life]*6
        cycle=k+r["prefix"]
        ancestor=[]
        pattern=[]
        for t in range(1,cycle+2*r["period"]):
            y=(t-1)%6
            q=[max(0,max(v,w)+life+1-t) for v,w in zip(h,l)]
            hit=int(q[y]>0 and b//4==(y+3)%6)
            assert (t>=k or not hit) and (t!=k or hit and x==y)
            assert t<k or q[x]>0
            src=""
            if hit:
                if h[y]+life>=t:
                    src+="H"
                if l[y]+life>=t:
                    src+="L"
                assert src
                if t>k and y!=x and l[y]<k:
                    ancestor.append((t,y,src))
            c,i=old[a] if t<=k else (-1,-1)
            d,j=(flip if hit else normal)[b]
            if cycle<=t<cycle+r['period'] and hit:
                pattern.append(f"{t-cycle}.{(y-x)%6}.{(j-x)%6 if j>=0 else 'v'}")
            if r==selected:
                sample.append((t,y,a,b,*q,hit,src,i,j,d))
            if i>=0:
                h[i]=t
            if j>=0:
                l[j]=t
            a,b=(c if t<k else -1),d
        detail.append((life,r["seed"],r["heavy"],r["light"],k,x,r['apart'],r['ring'],
                       len(ancestor),*(ancestor[0] if ancestor else (-1,-1,"-")),"_".join(pattern)))
    for life in (16,20):
        s=[r for r in detail if r[0]==life]
        print(life,"earliest unrenewed non-target contact",Counter(r[-2] for r in s))
        print(life,"contacts per history",Counter(r[8] for r in s))
        print(life,"top cycle descriptions",Counter(r[-1] for r in s).most_common(4))
    emit('track.csv','life seed heavy light hit target apart ring inherited first edge source pattern',detail)
    emit('pulse.csv','t rod heavy light q0 q1 q2 q3 q4 q5 signal source heavycoat lightcoat after',sample)


if __name__=="__main__":
    recount()
