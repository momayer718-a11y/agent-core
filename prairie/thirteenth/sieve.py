"""Lock the fifth test population without computing a loaded fan."""
from collections import Counter
from pathlib import Path
from atlas import BOUNDARY
from fan import ambiguous, passive
from wheels import contact, distance, edges, graph, publish, sys
import csv

COLUMNS = ("none","several","one_at_root","one_indirect","eligible_first",
           "geometry","with_twin","tests","sites","pairs")


def run(folder):
    with (folder/"fresh.csv").open() as f:
        raw = list(csv.reader(f))[1:]
    counts = [["mask","a",*COLUMNS]]
    tests = [["mask","a","j","s","u","first_time","b","c","d"]]
    for rowno, row in enumerate(raw):
        if rowno % 2000 == 0:
            print("Screen",rowno,"of",len(raw),flush=True)
        n,m,a,same,subset,classes = map(int,row)
        assert n==9 and m>BOUNDARY
        g = graph(n,m)
        delta = [distance(g,i) for i in range(n)]
        possible = [e for i,e in enumerate(edges(n)) if subset>>i&1]
        arrangements = ambiguous(g,possible)
        cut = contact(g,a)
        volume = Counter()
        for j in range(1,49):
            control = passive(cut,n,j)
            jobs = [(i,u,t) for i,(u,t) in enumerate(control) if u >= 0]
            if len(jobs)!=1:
                volume["none" if not jobs else "several"]+=1
                continue
            s,u,t = jobs[0]
            if a==s or a==u:
                volume["one_at_root"]+=1
                continue
            if u not in g[s]:
                volume["one_indirect"]+=1
                continue
            volume["eligible_first"]+=1
            can,twins,ok = False,False,False
            for b, pairs in enumerate(arrangements):
                if min(delta[b][i] for i in (a,s,u))<2:
                    continue
                can=True
                selected=False
                for c,e in pairs:
                    if len({a,s,u,b,c,e})<6 or len(g[c])!=len(g[e]):
                        continue
                    twins=True
                    if cut[b,c][j-1] or cut[b,e][j-1]:
                        continue
                    assert control[b]==(-1,0)
                    tests.append([m,a,j,s,u,t,b,c,e])
                    ok=selected=True
                    volume["pairs"]+=1
                volume["sites"]+=int(selected)
            volume["geometry"]+=int(can)
            volume["with_twin"]+=int(twins)
            volume["tests"]+=int(ok)
        assert sum(volume[k] for k in COLUMNS[:5])==48
        counts.append([m,a,*(volume[k] for k in COLUMNS)])
    return {"screens.csv":counts,"eligible.csv":tests}


if __name__=="__main__":
    publish(run(Path(sys.argv[1])),sys.argv[2])
