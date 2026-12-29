"""An interval-sum calculation independent of feed.py.
A slot is blocked at capacity c iff the largest net load on any interval exceeds c.
"""
from collections import Counter
from itertools import product
from tables import read


def required(sequence):
    height = low = need = 0
    for step in sequence:
        height += step
        low = min(low, height)
        need = max(need, height-low)
    return need


def check():
    needs, summary, proof = Counter(), Counter(), Counter()
    for n in range(2,13):
        for rest in product((0,1), repeat=n-1):
            x = (1,) + rest
            if any(x == x[:k]*(n//k) for k in range(1,n)):
                continue
            g = x.index(0)
            # The 65th stroke shifts to the first empty beat in cumulative counts.
            def value(t, slow):
                return x[t%n]+(int(t == g)-int(t == 0))*slow
            for d in range(1-n,n):
                # Index by local time. Two whole periods both before and after suffice.
                times = range(-3*n,4*n)
                seqs = [tuple(value(t-d,remote)-value(t,local) for t in times)
                        for remote,local in ((0,0),(1,1),(0,1))]
                ell = abs(d)
                windows = [sum(x[(j+i)%n] for i in range(ell)) for j in range(n)]
                lo, hi = min(windows), max(windows)
                unique = d<0 and g>ell and windows[(1-ell)%n]>lo
                for name, sign in (("far_in",1), ("near_in",-1)):
                    need = [required(sign*i for i in v) for v in seqs]
                    base, self_feed, idle = need
                    assert base == hi-lo and base <= self_feed and base <= idle
                    needs[n,name,d,*need] += 1
                    for cap in range(1,n+1):
                        if cap<base:
                            summary[n,d,name,cap,"preblocked"] += 1
                            continue
                        left, right = cap>=self_feed, cap>=idle
                        # Reverse the wiring, then feed both sides the same histories.
                        chosen = tuple(int(cap >= h) for h in (self_feed, idle))
                        assert (chosen[::-1] == tuple(int(cap >= h) for h in (idle,self_feed))
                                and all(tuple(cap>=z for z in pair) == result
                                        for pair,result in [((base,base),(True,True)),
                                                            ((self_feed,self_feed),(left,left)),
                                                            ((idle,idle),(right,right))]))
                        result = ("both" if left else "independent") if right else (
                                  "follower" if left else "neither")
                        assert (result=="follower") == (unique and cap == hi-lo), (x,d,cap,need)
                        proof[name,result] += 1
                        summary[n,d,name,cap,result] += 1
    for r in read("needs"):
        key = int(r["n"]), r["layout"], *(int(r[f]) for f in ("d","ordinary","follower","independent"))
        assert needs.pop(key) == int(r["cases"])
    assert not needs
    for r in read("feed"):
        for code in ("both","neither","follower","independent","preblocked"):
            key = (int(r["n"]),int(r["d"]),r["layout"],int(r["cap"]),code)
            assert summary.pop(key,0) == int(r[code])
    assert not summary
    print("All interval sums and the exact one-sided criterion agree",dict(proof), flush=True)


if __name__ == "__main__":
    check()
