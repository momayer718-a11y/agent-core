"""Compare the full local input in two shifted installations of the same rings."""
from collections import Counter, defaultdict
from crossing import emit
from freight import loads, category
from pressure import lane, chute

DENSITY = ("full","spare")


def track(n,m,w,j,tau):
    return (lane(n,m,0,0,0),lane(n,m,w,0,0),lane(n,m,w,j,tau))


def read(n,a,free,v,ell):
    pre = (1<<ell)-1
    return ((a.flow[v-ell]<<ell) | (free.flow[v]&pre)) & ((1<<(5*n))-1)


def candidates(n,w,m,free,a,b,j):
    # At 3n both streams are free. At 4n no old hooks can be in flight.
    assert max(a.begin,b.begin)<=3*n
    old = (1<<n)-1
    cap = (1<<(5*n))-1
    for v in range(j+2,n-1):
        if v<3:
            continue
        left,right = a.flow[v]&cap,b.flow[v]&cap
        if left==right:
            continue
        past = free.flow[v]&old
        for ell in range(1,v-1):
            releases = read(n,a,free,v,ell)
            yield v,(ell,past,releases,left,right)


def drops(n,x,y):
    return chute(x,y,4*n,5*n,6*n).fall


def coverage(n,w):
    results = []
    counts = {k:Counter() for k in DENSITY}
    for m in loads(n):
        free = lane(n,m,0,0,0)
        a = lane(n,m,w,0,0)
        if not a.waited:
            continue
        key = "full" if 2*m.bit_count()==n else "spare"
        score = counts[key]
        paired = set()
        for j in range(1,n-3):
            for t in range(w,n-3):
                b = lane(n,m,w,j,t)
                if not b.waited:
                    continue
                table = defaultdict(list)
                for v,entry in candidates(n,w,m,free,a,b,j):
                    ell,past,x,y,z = entry
                    score["eligible"] += 1
                    for lower in table.get((ell,past,x,z,y),()):
                        # x, y and z have agreed through a complete free period.
                        # Restore one more lap for the actual load check.
                        xb = read(n,a,free,v,ell) | ((x>>(4*n))<<(5*n))
                        earlier = drops(n,xb,b.flow[v])
                        later = drops(n,xb,a.flow[v])
                        assert earlier==drops(n,xb,a.flow[lower])
                        assert later==drops(n,xb,b.flow[lower])
                        assert (m<<n|m)>>((v-lower)%n) & ((1<<n)-1)==m
                        row = [m,ell,j,t,lower,v,list(earlier),list(later)]
                        results.append(row)
                        paired.update(((ell,j,t,lower),(ell,j,t,v)))
                        score["pairs"] += 1
                        for p,(f,g) in enumerate(zip(earlier,later)):
                            score[str(p)+"/"+category((f,g))+"/"+category((g,f))] += 1
                    table[entry].append(v)
        score["paired"] += len(paired)
    for group in counts.values():
        group["unpaired"] = group["eligible"]-group["paired"]
    results.sort()
    actual = {tuple(item[:6]) for item in results}
    assert len(actual)==len(results)
    formula = []
    if n%2==0 and w==1:
        r = n//2
        m = sum(1<<i for i in range(0,n,2))
        for ell in range(1,r):
            for tau in range(1,n-3):
                j = tau+2*ell
                if r-ell>=2 and r+2*ell<=n-2 and j<=r-2:
                    formula.append((m,ell,j,tau,r,r+2*ell))
    return dict(n=n,w=w,counts=counts,matches=results,family=len(formula),
                exceptions=[list(item) for item in formula if item not in actual])


def example(n,w,row):
    m,ell,j,tau,l,r,fa,fb = row
    free,a,b = track(n,m,w,j,tau)
    ordered = []
    for v,first,second in ((l,a,b),(r,b,a)):
        pre = free.flow[v]&((1<<n)-1)
        packed = []
        for tape in (read(n,a,free,v,ell),first.flow[v],second.flow[v]):
            tape = pre | (tape<<n)
            packed.append(["".join(str((tape>>i)&1) for i in range(k,k+n))
                           for k in range(0,6*n,n)])
        ordered.append(packed)
    assert ordered[0]==ordered[1]
    return dict(n=n,w=w,match=row,periods=ordered[0])


def main():
    overall = {s:Counter() for s in DENSITY}
    family,failures = 0,0
    first,first_width = None,None
    for n in range(6,13):
        for w in range(1,5):
            row = coverage(n,w)
            emit(row)
            for key in DENSITY:
                overall[key].update(row["counts"][key])
            family += row["family"]
            failures += len(row["exceptions"])
            if row["matches"]:
                if first is None:
                    first = example(n,w,row["matches"][0])
                if w>1 and first_width is None:
                    first_width = example(n,w,row["matches"][0])
            chute.cache_clear()
    emit(dict(n="all",w="all",counts=overall,family=family,failures=failures,
              first=first,first_long=first_width))


if __name__ == "__main__":
    main()
