"""Post-run replay of every single next sender reaching a member of a previously tied pair."""
import csv
from pathlib import Path
from fractions import Fraction
from wheels import graph, publish, sys
from fan import stage


def run(folder):
    paths = [["example","local","time","den",*["x"+str(i) for i in range(9)],
              "active_s","active_b","issued","speed_before"]]
    bounds = [["example","mask","a","j","s","u","first_time","b","c","d","split","next_time",
               "result","lower","upper","lower_event","upper_event"]]
    def show(k):
        return " ".join(map(str,k))
    candidates = [r for r in csv.DictReader((folder/"outcomes.csv").read_text().splitlines())
                  if r["status"] in ("neighbor","other")]
    for idx,r in enumerate(candidates,1):
        key = [int(r[k]) for k in "mask a j s u first_time b c d split next_time".split()]
        m,a,j,s,u,initial,b,c,e,split,end = key
        threshold=Fraction(j,16)
        sides={}
        for local in (0,1):
            g=graph(9,m)
            ans,delta,frames=stage(g,a,j,[(c,e)],coupled=bool(local),trace=True)
            assert ans[s]==(u,initial)
            assert (delta=={(c,e):split}) if local else not delta
            assert ans[b]==((int(r["recipient"]),end) if local else (-1,0))
            live=[tuple(k for k in range(9) if k!=i) for i in range(9)]
            for t,x,v,q,loads,arms in frames:
                if t<=end:
                    for i,pts in enumerate(live):
                        for k in pts:
                            amount = Fraction(abs(x[i]-x[k]),q)
                            lower=amount<=threshold
                            if lower not in sides or (amount>sides[lower][0] if lower else amount<sides[lower][0]):
                                sides[lower]=(amount,show([local,t,i,k]))
                sent=sorted((i,l) for i,(l,time) in enumerate(ans) if time==t and l>=0)
                paths.append([idx,local,t,q,*x,show(arms[s]),show(arms[b]),
                              show([str(i)+">"+str(l) for i,l in sent]),
                              show([Fraction(v[l],q) for i,l in sent])])
                live=arms
        lo,x1=sides[True]
        hi,x2=sides[False]
        assert (lo,hi)==(Fraction(r["closed_lower"]),Fraction(r["open_upper"]))
        bounds.append([idx,*key,r["status"],str(lo),str(hi),x1,x2])
    return {"intervals.csv":bounds,"motion.csv":paths}


if __name__=="__main__":
    publish(run(Path(sys.argv[1])),sys.argv[2])
