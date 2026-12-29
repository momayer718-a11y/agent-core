"""Independent audit from gaps, labelled advances and ordered event times."""
from collections import Counter, defaultdict
from functools import lru_cache
from itertools import combinations
from pathlib import Path
import json


def data(name):
    return [json.loads(row) for row in Path(name+".jsonl").read_text().splitlines()]


def starts(n):
    # Build by choosing positions instead of scanning bit strings.
    values = []
    for k in range(1,n//2+1):
        for xs in combinations(range(n),k):
            if all(y-x>=2 for x,y in zip(xs,xs[1:]+(xs[0]+n,))):
                values.append((sum(2**x for x in xs),xs))
    return sorted(values)


def decide(a,b):
    return {(False,False):"neither",(True,False):"correct",
            (False,True):"replay",(True,True):"both"}[a==-1,b==-1]


def formula():
    cross,shelves = data("crossing"),data("shelves")
    assert [r["size"] for r in cross]==[r["size"] for r in shelves]==[*range(6,17),"all"]
    overview = Counter()
    for n,raw,storage in zip(range(6,17),cross,shelves):
        fleet = starts(n)
        patterns = Counter()
        controls = Counter()
        analysis = Counter(wave_errors=0)
        clocks = defaultdict(Counter)
        volumes = defaultdict(Counter)
        terminals = defaultdict(Counter)
        relation = Counter()
        for m,xs in fleet:
            k = 0
            if xs[0]==0:
                k = 1
                for pos in reversed(xs[1:]):
                    if n-pos!=2*k:
                        break
                    k += 1
            analysis["fleet"] += 1
            analysis["cost"] += k
            patterns[len(xs),k] += 1
            for key in ("away_0_0_0","empty_0_0_0","bypass_1_0_0",
                        "blocked_0_1_","carry_1_1_","follow_1_1_"):
                controls[key+str(int(k>0)) if key.endswith("_") else key] += 1
        for (size,k),weight in patterns.items():
            for u,v in combinations(range(2,n-1),2):
                analysis["pairs"] += weight
                if k:
                    analysis["wait"] += weight
                    reach = n-k+1
                    label = "before_v" if v<reach else "only_v" if u<reach else "at_u"
                    analysis[label] += weight
                stop_a = n-v if v+k>n else -1
                stop_b = min(v,n+v-2*u) if u+k>n else v if k else -1
                if stop_a!=-1:
                    analysis["four"] += weight
                first_a = decide(stop_a,stop_b)
                first_b = decide(-1,v if k else -1)
                relation[first_a+"/"+first_b] += weight
                for drive,a,b in (("carry",stop_a,stop_b),("follow",-1,v if k else -1)):
                    for p,q in ((0,0),(0,1),(1,0),(1,1)):
                        field = drive+str(p)+str(q)
                        left,right = (-1 if p else a),(-1 if q else b)
                        clocks[field][f"{left}/{right}"] += weight
                        loads = (size if left==-1 else 0,size if right==-1 else 0)
                        volumes[field]["%d/%d"%loads] += weight
                        what = decide(left,right)
                        terms = terminals[field]
                        terms["all"] += weight
                        terms[what] += weight
                        if k:
                            terms["wait_"+what] += weight
                        if 0<=left<right:
                            terms["temporary_copy"] += weight
                        if 0<=left<v:
                            terms["true_early"] += weight
                        if 0<=right<v:
                            terms["copy_early"] += weight
                        if what=="correct":
                            terms["early" if right<v else "later"] += weight
                volumes["quiet"][f"{size}/{size}"] += weight
        assert controls==raw["controls"] and relation==raw["comparison"]
        assert analysis==storage["test"]
        assert raw["quiet"]["receipts"]==volumes["quiet"]
        assert raw["quiet"]["fall"]=={"-1/-1":analysis["pairs"]}
        for f in ("carry","follow"):
            assert raw[f]["fall"]==clocks[f+"00"]
            assert raw[f]["receipts"]==volumes[f+"00"]
        for f,(nobs,_,times,units) in storage["book"].items():
            assert (terminals[f],clocks[f],volumes[f])==(nobs,times,units)
        assert len(storage["book"])==8
        overview.update(analysis)
    assert shelves[-1]["test"]==overview
    return overview


def schedules(n,xs):
    """For each labelled car, store only the unwrapped sites where it waits."""
    horizon = 5*n

    def waits(j,start,width):
        until = start+width
        positions = list(xs)
        delayed = [[] for x in xs]
        hit = False
        for tick in range(2*n+1):
            ahead = positions[1:]+[positions[0]+n]
            if tick>=until and all(y-x>=2 for x,y in zip(positions,ahead)):
                break
            for i,(x,y) in enumerate(zip(positions,ahead)):
                if y==x+1:
                    delayed[i].append(x)
                elif start<=tick<until and x%n==j:
                    delayed[i].append(x)
                    hit = True
                else:
                    positions[i] = x+1
        else:
            raise AssertionError("no free tail")
        return tuple(map(tuple,delayed)),hit

    def departures(lags):
        # A car starting at x reaches its k-th edge after k scheduled moves
        # and every extra wait up to and including that edge.
        from bisect import bisect_right
        table = [[] for _ in range(n)]
        for x,stops in zip(xs,lags):
            for k in range(horizon):
                when = k+bisect_right(stops,x+k)
                if when<horizon:
                    table[(x+k)%n].append(when)
        result = tuple(tuple(sorted(col)) for col in table)
        for col in result:
            assert len(set(col))==len(col)
            assert sum(t>=4*n for t in col)==len(xs)
            assert tuple(t+n for t in col if 3*n<=t<4*n)==tuple(t for t in col if t>=4*n)
        return result

    departures = lru_cache(maxsize=256)(departures)

    def get(j,tau,w):
        delays,affected = waits(j,tau,w)
        # Check the post-hoc gap law on every labelled car before aggregation.
        wait,index = min(((j-tau-x)%n,i) for i,x in enumerate(xs))
        amount = max(0,w-wait)
        assert affected==bool(amount)
        for step in range(len(xs)):
            i = (index-step)%len(xs)
            if step:
                gap = (xs[(i+1)%len(xs)]-xs[i])%n
                amount = max(0,amount+2-gap)
            assert len(delays[i])==amount
        return departures(delays),int(affected)

    return get


def pallet(n,free,real,u,v):
    gap = v-u
    return tuple(x for x in free[v] if x<gap)+tuple(
        t+gap for t in real[u] if t+gap<5*n)


def paired(x,y):
    """Compare ordered arrivals. No running count of signed impulses."""
    inf = 1000
    shortage = next((t for t,a in zip(y,x+(inf,)) if t<a),inf)
    overflow = []
    for p in (0,1,2):
        overflow.append(next((t for t,b in zip(x[p:],y+(inf,)) if t<b),inf))
    drops = tuple(t if t<inf else -1 for t in (min(s,shortage) for s in overflow))
    return drops,sum(t<inf for t in overflow),int(shortage<inf)


paired = lru_cache(maxsize=30000)(paired)


def marginal(freq):
    result = {k:Counter() for k in ("timing","goods","outcomes")}
    for (arm,pop,ta,tb),weight in freq.items():
        for cap,(a,b) in enumerate(zip(ta,tb)):
            head = f"{arm}{cap}/"
            result["timing"][head+f"{a}/{b}"] += weight
            result["outcomes"][head+decide(a,b)] += weight
            result["goods"][head+f"{pop*(a<0)}/{pop*(b<0)}"] += weight
    return result


def compare(n,w,m,free,real,second,score,found):
    # Enumerate pairs of outlets directly, with no indexing by observed signals.
    endpoints = set()
    for (j,tau),(other,hit) in second.items():
        if tau<w or not hit:
            continue
        distinct = [v for v in range(j+2,n-1) if other[v]!=real[v]]
        score["eligible"] += sum(v-2 for v in distinct)
        for lo,hi in combinations(distinct,2):
            if free[lo]!=free[hi] or other[lo]!=real[hi] or other[hi]!=real[lo]:
                continue
            for gap in range(1,lo-1):
                x = pallet(n,free,real,lo-gap,lo)
                if x!=pallet(n,free,real,hi-gap,hi):
                    continue
                first = paired(x,real[lo])[0]
                second_side = paired(x,real[hi])[0]
                found.append([m,gap,j,tau,lo,hi,list(first),list(second_side)])
                score["pairs"] += 1
                for v in (lo,hi):
                    endpoints.add((gap,j,tau,v))
                for p,(a,b) in enumerate(zip(first,second_side)):
                    score[f"{p}/{decide(a,b)}/{decide(b,a)}"] += 1
    score["paired"] += len(endpoints)


def predict(n,w):
    if n%2:
        return []
    found = []
    r = n//2
    for e in range(min(w,2)):
        mask = sum(2**i for i in range(e,n,2))
        for gap in range(1,n-3):
            for x in range(1,gap+1):
                for tau in range(w,r-1-gap-x):
                    pos = tau+2*gap
                    lo,hi = r+gap-x,r+gap+x
                    times = []
                    for d in (gap-x,gap):
                        required = min(d,(w-e+1)//2)
                        lost = e+r+gap-x-2*d
                        times.append([lost+2*p if p<required else -1 for p in range(3)])
                    found.append([mask,gap,pos,tau,lo,hi,*times])
    return sorted(found)


def wider(n,w,published,twins):
    freq,classes,shifts,room = (Counter() for _ in range(4))
    main = Counter()
    counts = {"full":Counter(),"spare":Counter()}
    found = []
    safe = (-1,-1,-1)
    for m,xs in starts(n):
        main["fleet"] += 1
        pop = len(xs)
        get = schedules(n,xs)
        free,_ = get(0,0,0)
        real,hit = get(0,0,w)
        other = {(j,t):get(j,t,w) for j in range(1,n-3) for t in range(1,n-3)}
        if hit:
            score = counts["full" if 2*pop==n else "spare"]
            compare(n,w,m,free,real,other,score,found)
        for v in range(3,n-1):
            # Group common arrival calendars independent of the two ports.
            hist = defaultdict(list)
            for (j,t),(stream,blocked) in other.items():
                if j<v-1:
                    hist[stream[v],str(hit)+str(blocked)].append((j,t))
            for (stream,_),points in hist.items():
                tb = paired(free[v],stream)[0]
                freq["b",pop,safe,tb] += len(points)*(v-2)
            for u in range(2,v):
                x = pallet(n,free,real,u,v)
                ta,need,deficit = paired(x,real[v])
                assert not deficit and need<=(w+1)//2
                old = paired(x,free[v])[0]
                main["base"] += 1
                main["a_held"] += hit
                main["a_overflow"] += int(ta[1]!=-1)
                room[f"{hit}/0/{need}"] += 1
                freq["clear",pop,safe,safe] += 1
                freq["parallel",pop,ta,ta] += 1
                freq["a",pop,ta,old] += 1
                for (stream,status),points in hist.items():
                    tb = paired(x,stream)[0]
                    weight = len(points)
                    freq["both",pop,ta,tb] += weight
                    shifts[ta,old,tb] += weight
                    eq = int(stream==x)
                    same = int(stream==real[v])
                    prev = decide(ta[1],old[1])
                    now = decide(ta[1],tb[1])
                    for j,t in points:
                        align = "offset" if j!=t else "equal" if j+u!=v else "aligned"
                        span = "overlap" if t<w else "apart"
                        classes[status,align,span,eq,same,prev,now] += 1
    for field,value in marginal(freq).items():
        assert value==published[field],(n,w,field)
    changes = Counter()
    for (ta,old,tb),weight in shifts.items():
        for p,(a,b,c) in enumerate(zip(ta,old,tb)):
            changes[f"{p}/{decide(a,b)}/{decide(a,c)}"] += weight
    assert changes==published["changes"] and room==published["space"]
    assert {"/".join(map(str,k)):v for k,v in classes.items()}==published["groups"]
    for (hit,kind,span,eq,same,before,after),weight in classes.items():
        main["pairs"] += weight
        main[hit] += weight
        main["hook"] += weight*eq
        main["car"] += weight*same
        if kind=="aligned":
            assert eq
            main["aligned"] += weight
        if after=="replay":
            for name in ("replay","replay_"+kind,"replay_"+span):
                main[name] += weight
            if eq:
                main["replay_exact"] += weight
            if span=="apart":
                main["apart_"+kind] += weight
                if eq:
                    main["apart_exact"] += weight
                if kind=="offset" and not eq:
                    main["apart_inexact_offset"] += weight
    assert main==Counter(published["counts"]) and not published["errors"]
    for key,c in counts.items():
        c["unpaired"] = c["eligible"]-c["paired"]
        assert c==Counter(twins["counts"][key])
    assert sorted(found)==predict(n,w)==twins["matches"]
    assert not twins["exceptions"]
    assert twins["family"]==sum(w==1 and hi-lo==2*g for _,g,_,_,lo,hi,*_ in found)
    return dict(n=n,w=w,counts=+main,dual=counts,law=len(found))


def output(row):
    print(json.dumps(row,sort_keys=True,separators=(",",":")),flush=True)


def main():
    output(dict(short=formula()))
    long,twins = data("pressure"),data("twins")
    expected = [(n,w) for n in range(6,13) for w in range(1,5)]
    for lines in (long,twins):
        assert [(r["n"],r["w"]) for r in lines]==expected+[("all","all")]
    sums = Counter()
    dual = {k:Counter() for k in ("full","spare")}
    for (n,w),p,q in zip(expected,long,twins):
        row = wider(n,w,p,q)
        output(row)
        sums.update(row["counts"])
        for field,c in dual.items():
            c.update(row["dual"][field])
        paired.cache_clear()
    assert sums==long[-1]["counts"] and dual==twins[-1]["counts"]
    output(dict(n="all",w="all",counts=sums,dual=dual))


if __name__=="__main__":
    main()
