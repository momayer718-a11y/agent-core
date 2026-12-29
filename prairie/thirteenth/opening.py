"""Uniform trays on graphs admitting ties beyond the invariant partition."""
from collections import Counter
from pathlib import Path
import csv
from wheels import advance, at_rest, contact, distance, edges, graph, publish, sys
from fan import ambiguous, passive, stage, tied
from impact import launch, series

EVENTS = ("locations","split","live","used","wrong","dropped","other","still")
GROUPS = ("all","remote")


def exempt(g, a, j, stop, outsourced, pair):
    n = len(g)
    active = [set(range(n))-{b} for b in range(n)]
    state = at_rest(n, (a,))
    y, k = -1, 0
    changed = 0
    for t in range(1,129):
        x,v,q = state = advance(g,*state)
        if not changed and x[pair[0]] != x[pair[1]]:
            changed = t
        load = []
        for b, left in enumerate(active):
            if not left:
                continue
            left.difference_update([i for i in left if 16*abs(x[i]-x[b])>q*j])
            if len(left) < 2:
                h = left.pop() if left else -2
                if b == stop:
                    y,k = h,t
                if h>=0 and b not in outsourced:
                    load.append(h)
        if load:
            state = launch(state,load)
    return y,k,changed


def event_code(events):
    return " ".join(str(u)+"@"+str(t) for u,t in events)


def compute(folder):
    raw = list(csv.reader((folder/"candidates.csv").read_text().splitlines()))[1:]
    summary, checks, routes = Counter(),Counter(),Counter()
    first = {}
    worked = [["n","mask","root","j","hub","direct","other","split","dest","tick",
               "external","loaded","earlier_sources"]]
    interventions = [["n","mask","root","j","hub","direct","other","source","normal_target",
                      "when","alternative","alternative_time","split"]]
    log = [["n","mask","root","layouts","layouts_split","locations","split","live","used","wrong",
            "dropped","other","still"]]
    for index,row in enumerate(raw):
        n,m,a,ordinary,subset,colors = map(int, row)
        if index%200 == 0:
            print("Uniform installations",index,"of",len(raw),flush=True)
        g = graph(n,m)
        d = distance(g,a)
        same = tied(n,series(g,a,n))
        assert sum(1<<i for i,e in enumerate(edges(n)) if e in same) == ordinary
        unguarded = [e for i,e in enumerate(edges(n)) if subset>>i & 1]
        assert unguarded
        classes = str(colors).zfill(n)
        assert [e for e in same if classes[e[0]]!=classes[e[1]]] == unguarded
        ports = ambiguous(g,unguarded)
        cut = contact(g,a)
        rootstats = Counter()
        for j in range(1,49):
            before = passive(cut,n,j)
            if max(dest for dest,t in before) < 0:
                # No first load is possible, so the unmodified path is exact.
                after, split, state_log = before, {}, []
            else:
                after, split, state_log = stage(g,a,j,same,trace=True)
            assert set(split).issubset(unguarded)
            rootstats["layouts"] += 1
            rootstats["layouts_split"] += int(bool(split))
            checks[n,"pair_layouts"] += len(unguarded)
            checks[n,"pair_splits"] += len(split)
            for b,options in enumerate(ports):
                if not options:
                    continue
                status = {"locations"}
                dest, stamp = after[b]
                example = {}
                for c,e in options:
                    time = split.get((min(c,e),max(c,e)))
                    if not time:
                        continue
                    status.add("split")
                    alive = time == 1 or all(i in state_log[time-2][-1][b] for i in (c,e))
                    if alive:
                        status.add("live")
                    if dest in (c,e):
                        assert alive and stamp>=time
                        status.add("used" if dest==c else "wrong")
                    for tag, fits in (("split",True),("live",alive),("used",dest==c),("wrong",dest==e)):
                        if fits:
                            example.setdefault(tag,(c,e,time))
                if "split" in status and "used" not in status and "wrong" not in status:
                    status.add("still" if dest==-1 else "dropped" if dest==-2 else "other")
                for tag in status:
                    rootstats[tag]+=1
                for group in ("all","remote") if d[b]>=2 else ("all",):
                    for tag in status:
                        summary[n,group,tag]+=1
                    for tag,(c,e,time) in example.items():
                        key=(n,m,a,j,b,c,e)
                        cell=(n,group,tag)
                        if cell not in first or key<first[cell][:7]:
                            first[cell]=(*key,time,dest,stamp,event_code(before),event_code(after))
                if "used" not in status and "wrong" not in status:
                    continue
                c,e,time=example["used" if "used" in status else "wrong"]
                order=sorted((t,i,u) for i,(u,t) in enumerate(after) if u>=0 and t<stamp)
                assert order and before[b][0] not in (c,e)
                worked.append([n,m,a,j,b,c,e,time,dest,stamp,event_code(before),event_code(after),
                               " ".join(str(i) for t,i,u in order)])
                # Outsource the work of a single tray, leaving its load path free to change.
                if dest == c:
                    for t,i,u in order:
                        new,k,delta = exempt(g,a,j,b,{i},(c,e))
                        interventions.append([n,m,a,j,b,c,e,i,u,t,new,k,delta])
                        routes[n,"replays"]+=1
                        routes[n,"changed"]+=int(new!=dest)
                        routes[n,"retied"]+=int(not delta)
        log.append([n,m,a,rootstats["layouts"],rootstats["layouts_split"],
                    *(rootstats[tag] for tag in EVENTS)])
    count = [["n","scope",*EVENTS]]
    replays = [["n","pair_layouts","pair_splits","replays","changed","retied"]]
    for n in range(6,10):
        replays.append([n,checks[n,"pair_layouts"],checks[n,"pair_splits"],
                        routes[n,"replays"],routes[n,"changed"],routes[n,"retied"]])
        for group in GROUPS:
            agg = [summary[n,group,k] for k in EVENTS]
            assert agg[1] == sum(agg[3:])
            count.append([n,group,*agg])
    return {"root_tests.csv":log,"openings.csv":count,"replays.csv":replays,
            "open_cases.csv":[["size","scope","event",*worked[0][:-1]],
                             *[[*k,*v] for k,v in sorted(first.items())]],
            "landings.csv":worked,"exempt.csv":interventions}


if __name__ == "__main__":
    publish(compute(Path(sys.argv[1])), sys.argv[2])
