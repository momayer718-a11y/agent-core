"""Check the mature cycles, withdrawal rows and missed events using side pairs."""
from pathlib import Path
from collections import defaultdict, Counter
import csv
from replay import Rows, entry, number
from proof import setup, identify

ROOT = Path(__file__).resolve().parent


def numeric(name):
    with (ROOT/name).open() as fp:
        for r in csv.DictReader(fp):
            yield {k:int(v) for k,v in r.items()}


def run(board,start,target,rule,clock=None,p=0,idle=False):
    _,h,f,g,k,horiz = board
    x,z,w,q = start
    a,b = entry(z,6),entry(w,6)
    expiries = list(q)
    dates,states,events = {},[],[]
    gap = end = back = 0
    for j in range(1,32769):
        due = expiries[x]>=j
        if rule=="tape":
            due = clock[(p+j-1)%len(clock)][3][x]>0
        on = due and b[1]==(x+3)%6
        if j==1 and rule in ("live","tape"):
            assert on
            on = False
        a,b = f[a],(k if on else g)[b]
        paint = -1 if idle else horiz.get(a,-1)
        if rule=="off" or rule=="old" and j>1 or rule=="partial" and paint==target:
            paint = -1
        if paint!=-1:
            expiries[paint] = j+h
        if b in horiz:
            expiries[horiz[b]] = j+h
        q = tuple(max(t-j,0) for t in expiries)
        if not q[target]:
            end = j
            gap = gap or j
        x = (x+1)%6
        state = (x,number(a,6),number(b,6),q)
        events.append((int(on),paint,horiz.get(b,-1)))
        states.append(state)
        phase = (p+j)%len(clock) if clock else 0
        if clock and state==clock[phase] and not back:
            back = j
        key = phase,state
        if key in dates:
            cut = dates[key]
            return (gap,int(not gap),int(end<=cut),back,cut,j-cut),states,events
        dates[key] = j
    raise AssertionError("unsettled")


def reconstruct():
    found = defaultdict(list)
    for r in [*numeric("echo.csv"),None]:
        if r is None:
            seed = 293135
            board,pair = setup(seed,6,16)
            a,b = [number(v,6) for v in pair]
        else:
            if r["live"]!=1 or r["unknown"]:
                continue
            seed,a,b = (r[t] for t in ("seed","heavy","light"))
            board,_ = setup(seed,6,16)
            pair = (entry(a,6),entry(b,6))
        label,(u,v,w) = identify(board,pair,78)
        target = label[1]
        start = (target,number(u,6),number(v,6),w)
        stats,states,_ = run(board,start,target,"old" if r is None else "keep")
        assert stats[1]
        tail = states[stats[4]:]
        first = min(tuple(tail[j:]+tail[:j]) for j in range(len(tail)))
        prefix = next(i for i,v in enumerate([start]+states) if v in first and (i or r))
        found[r is None,seed,target,first].append((a,b,prefix))
    return found


def check():
    data = reconstruct()
    irows = Rows("ring.csv")
    tracks = {j:g for j,g in enumerate(sorted(data),1)}
    for j,key in tracks.items():
        old,seed,focus,cycle = key
        a,b,prefix = data[key][0]
        freq = sum(bool(q[x]) and w//4==(x+3)%6 for x,_,w,q in cycle)
        irows.check(j,seed,a,b,focus,int(old),len(data[key]),prefix,len(cycle),freq)
    irows.done()
    for filename in ("curve.csv","loop.csv"):
        count = Counter()
        rows = Rows(filename)
        for j,(old,seed,target,clock) in tracks.items():
            if filename=="curve.csv" and old:
                continue
            board,_ = setup(seed,6,16)
            for phase,s in enumerate(clock):
                x,u,v,q = s
                if filename=="loop.csv" and not (q[x] and v//4==(x+3)%6):
                    continue
                policies = ("off","partial") if filename=="curve.csv" else ("live","tape")
                base = (j,phase,x,u,v,*q)
                results = []
                for rule in policies:
                    stats,states,events = run(board,s,target,rule,clock,phase,old)
                    results.extend(stats)
                    if seed==340474 and rule=="off":
                        tail = states[stats[-2]:]
                        assert all(not e[0] for e in events[stats[-2]:])
                        assert len(tail)==264 and all(t[2]==tail[i-8][2] for i,t in enumerate(tail))
                        assert {t[3][target] for t in tail}==set(range(9,17))
                        assert {t[2] for t in tail}=={2,5,7,8,30,33,123,124}
                rows.check(*base,*results)
                count[seed]+=1
        rows.done()
        print(dict(count))


if __name__=="__main__":
    check()
