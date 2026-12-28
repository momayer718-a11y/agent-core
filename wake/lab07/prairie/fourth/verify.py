"""Read-only replay by tracing each raindrop separately."""
import json
from random import Random

if not __debug__:
    raise RuntimeError("Run without optimization")


def trace(seed, slope, missing=-1):
    rng = Random(seed)
    z = [slope*r+rng.randrange(4) for r in range(9,0,-1) for _ in range(9)]
    frames = []
    for _ in range(sum(z)):
        nxt = {}
        for p in range(72):
            r,c = divmod(p,9)
            choices = [p+9]
            if r:
                choices.append(p-9)
            if c:
                choices.append(p-1)
            if c<8:
                choices.append(p+1)
            q = min(choices,key=lambda j:(z[j],(-9,-1,9,1).index(j-p)))
            if z[q]<z[p]:
                nxt[p] = q
        flow = [0]*81
        sea = set()
        sinks = 0
        for start in range(81):
            p = start
            while True:
                flow[p] += int(start!=missing)
                if p not in nxt:
                    break
                p = nxt[p]
            if p>=72:
                sea.add(start)
            else:
                sinks += int(start!=missing)
        assert len(sea-{missing})+sinks==81-int(missing>=0)
        frames.append((z,sea))
        cuts = [j for j,v in enumerate(flow)
                if v>3 and z[j]>1 and (j in nxt or j>=72)]
        if not cuts:
            return frames
        z = z.copy()
        for j in cuts:
            z[j] -= 1
    raise AssertionError(seed)


with open('data.jsonl') as source:
    for lo,n,slope in [(41000,500,1),(42000,1000,3)]:
        counts = [0]*3
        maps = [0]*3
        for seed in range(lo,lo+n):
            full = trace(seed,slope)
            flags = [set()]+[wet for _,wet in full]
            switches = [[t for t,(a,b) in enumerate(zip(flags,flags[1:]))
                         if i in a^b] for i in range(9)]
            expected = [seed,len(full)-1,switches]
            controls = {}
            hits = [0]*3
            for i in sorted(flags[1]&set(range(9))):
                hits[0] += 1
                hits[1] += int(i not in flags[-1])
                hits[2] += int(len(switches[i])>=3)
                if slope==3:
                    alt = trace(seed,slope,i)
                    diff = None
                    for t,((a,_),(b,_)) in enumerate(zip(full,alt)):
                        if a!=b:
                            assert all(x<=y for x,y in zip(a,b))
                            diff = [t,[j for j in range(81) if a[j]<b[j]]]
                            break
                    assert diff or len(full)==len(alt)
                    controls[str(i)] = [i in alt[-1][1],diff]
                    assert i not in alt[-1][1]
            if slope==3:
                expected.append(controls)
            assert json.loads(next(source))==expected,seed
            for j,h in enumerate(hits):
                counts[j] += h
                maps[j] += int(h>0)
        print(lo,counts,maps)
        assert (counts,maps)==(([0]*3,[0]*3) if slope==1 else
                               ([4612,4612,3],[992,992,3]))
    assert not source.read()
