"""Read-only independent checks on the exceptional graphs and all opposite outcomes."""
from pathlib import Path
from collections import Counter
from itertools import combinations
from math import comb, prod
import csv
import sys


def adj(n, m):
    e = list(combinations(range(n),2))
    return [pair for k,pair in enumerate(e) if m >> k & 1]


def profile(n, m, root):
    # Compare signed Laplacian powers without the mixing coefficients.
    es = adj(n, m)
    missing = [int(i==root) for i in range(n)]
    signatures = [[] for i in range(n)]
    for _ in range(n):
        u = [0] * n
        for i,k in es:
            u[i] += missing[i]-missing[k]
            u[k] += missing[k]-missing[i]
        for i in range(n):
            signatures[i].append(missing[i])
        missing = u
    # Split by the aggregate action of L on each block indicator, including its diagonal.
    col = [int(i==root) for i in range(n)]
    while True:
        z = [[0]*n for _ in range(n)]
        for i,k in es:
            z[i][col[i]] += 1
            z[i][col[k]] -= 1
            z[k][col[k]] += 1
            z[k][col[i]] -= 1
        parts = [(col[i],z[i]) for i in range(n)]
        nxt = [parts.index(k) for k in parts]
        if nxt == col:
            break
        col = nxt
    same, outside = 0, 0
    for bit,(i,k) in enumerate(combinations(range(n),2)):
        if signatures[i]==signatures[k]:
            same |= 1<<bit
            if col[i]!=col[k]:
                outside |= 1<<bit
        else:
            assert col[i]!=col[k]
    return same, outside, col


def verify_state(n,m,a,j,port,unburden,stop=128):
    # Compute lost distance from independent edge currents. Per edge, once past the
    # threshold the wire is absent forever. Arms need not be directed here.
    e = adj(n,m)
    still = [set(range(n))-{b} for b in range(n)]
    answers = [(-1,0)]*n
    u = [int(i==a) for i in range(n)]
    q,y = 2,[0]*n
    first = 0
    for t in range(1,stop+1):
        y = [v+w for v,w in zip(y,u)]
        if not first and y[port[0]]!=y[port[1]]:
            first=t
        v = [n*w for w in u]
        for i,k in e:
            v[i]+=u[k]-u[i]
            v[k]+=u[i]-u[k]
        receivers = Counter()
        for i in range(n):
            if answers[i][1]:
                continue
            still[i] = {k for k in still[i] if abs(y[i]-y[k])*16 <= j*q}
            if len(still[i])<2:
                dest = next(iter(still[i]),-2)
                answers[i] = (dest,t)
                if dest>=0 and i not in unburden:
                    receivers[dest]+=1
        q *= n
        f = prod(z+1 for z in receivers.values())
        u = [f*q - (q-v[i])*(f//(1+receivers[i])) for i in range(n)]
        y = [s*n*f for s in y]
        q *= f
        assert all(0<=s<q for s in u)
    return answers,first


def code(out):
    return " ".join(f"{x}@{t}" for x,t in out)


def audit(folder):
    def rows(name):
        return list(csv.reader((folder/(name+".csv")).read_text().splitlines()))[1:]
    labeled = [0]
    for n in range(1,10):
        labeled.append(2**comb(n,2) - sum(comb(n-1,k-1)*labeled[k]*2**comb(n-k,2) for k in range(1,n)))
    expected = {}
    for r in rows("orbits"):
        n,g,h,roots,tied,stable,exceptions,graphs,bases,recorded = map(int,r)
        assert labeled[n]==h and roots==g*n and tied==stable+exceptions
        assert recorded==min(2048,bases)
        expected[n]=recorded
    assert set(expected)=={6,7,8,9}
    sample = [list(map(int,r)) for r in rows("candidates")]
    assert sample==sorted(sample)
    registered = {(n,m,a):z for n,m,a,*z in sample}
    assert len(registered)==len(sample)
    count = Counter()
    for n,m,a,allbits,partial,labels in sample:
        x,y,c = profile(n,m,a)
        assert (x,y)==(allbits,partial) and y
        p = str(labels).zfill(n)
        assert all((c[i]==c[k])==(p[i]==p[k]) for i,k in combinations(range(n),2))
        count[n]+=1
    assert all(count[n]==v for n,v in expected.items())
    tests = rows("root_tests")
    assert len(tests)==len(sample)
    combined = Counter()
    for row,s in zip(tests,sample):
        n,m,a,tries,splits,*totals=map(int,row)
        assert [n,m,a]==s[:3] and tries==48 and 0<=splits<=tries
        assert totals[1]==sum(totals[3:]) and totals[0]>=totals[1]>=totals[2]
        assert totals[2]>=totals[3]+totals[4]
        combined[n]=[v+w for v,w in zip(combined[n] or [0]*len(totals),totals)]
    sites = {}
    for sn,scope,*numbers in rows("openings"):
        n=int(sn)
        sites[n,scope]=list(map(int,numbers))
        if scope=="all":
            assert list(map(int,numbers))==(combined[n] or [0]*len(numbers))
    used = Counter()
    required = set()
    for row in rows("landings"):
        n,m,a,j,b,c,e,t,k,s=map(int,row[:10])
        assert (n,m,a) in registered
        es=adj(n,m)
        assert tuple(sorted([b,c])) in es and tuple(sorted([b,e])) not in es
        after,split = verify_state(n,m,a,j,(c,e),set())
        before,zero = verify_state(n,m,a,j,(c,e),set(range(n)))
        assert split==t<=s and zero==0
        assert code(before)==row[10] and code(after)==row[11] and after[b]==(k,s)
        prior = sorted((time,i) for i,(dest,time) in enumerate(after) if dest>=0 and time<s)
        assert prior and [i for time,i in prior]==list(map(int,row[12].split()))
        if k==c:
            for time,i in prior:
                required.add((n,m,a,j,b,c,e,i,after[i][0],time))
        else:
            assert k==e
        used[n,"all",k==c]+=1
        if b!=a and tuple(sorted([a,b])) not in es:
            used[n,"remote",k==c]+=1
    for (n,scope),v in sites.items():
        assert v[3:5]==[used[n,scope,True],used[n,scope,False]]
    for r in rows("exempt"):
        n,m,a,j,b,c,e,i,u,t,h,w,z=map(int,r)
        required.remove((n,m,a,j,b,c,e,i,u,t))
        counter,split=verify_state(n,m,a,j,(c,e),{i})
        assert counter[b]==(h,w) and counter[i]==(u,t) and split==z
    assert not required
    print("Verified",len(sample),"profiles,",len(rows("landings")),"landings and",
          len(rows("exempt")),"individual load removals.")


if __name__ == "__main__":
    audit(Path(sys.argv[1]) if len(sys.argv)>1 else Path(__file__).resolve().parent)
