"""Descriptive benchmarks under exchangeability, conditional on the observed tables."""
from collections import Counter
from itertools import permutations
from math import comb
from pathlib import Path
from statistics import mean
import sys

from .audit import audit
from .lineage import trace


def combine(a,b):
    result = Counter()
    for u,n in a.items():
        for v,m in b.items():
            result[u+v] += n*m
    return result


def moments(hist,observed):
    n = hist.total()
    exp = sum(k*w for k,w in hist.items())/n
    return (observed,exp,sum(w for k,w in hist.items() if k<=observed)/n,
            sum(w for k,w in hist.items() if k>=observed)/n)


def rank_null(data,loose=False):
    paths,_ = trace(data,loose)
    copies = Counter(c[-2] for c in paths.values() if len(c)>1)
    total = best = 0
    anybest = Counter({0:1})
    accuracy = Counter({0:1})
    rounds = max(k[1] for k in data)
    for i in range(4):
        for t in range(rounds):
            keys = [(i,t,k) for k in range(4)]
            n = [copies[k] for k in keys]
            a = [data[k].hits for k in keys]
            if sum(n)==0:
                continue
            def overlap(v):
                return int(any(h==max(v) and r==max(n) for h,r in zip(v,n)))
            def value(v):
                return sum(h*r for h,r in zip(v,n))
            total += value(a)
            best += overlap(a)
            anybest = combine(anybest,Counter(overlap(p) for p in permutations(a)))
            accuracy = combine(accuracy,Counter(value(p) for p in permutations(a)))
    print('winner overlap, expected, tails',moments(anybest,best))
    raw = moments(accuracy,total)
    print('copies, weighted hits, expected, tails',copies.total(),
          raw[0]/copies.total(),raw[1]/copies.total(),*raw[2:])


def within(data):
    # For each opened body, permute the M mask within radar-covered / blind strata.
    dist = Counter({0:1})
    observed = n = 0
    from .host import truth
    for x in data.values():
        if not x.pick:
            continue
        for missing in (False,True):
            sites = [j for j,b in enumerate(x.item['body'])
                     if b!='?' and (x.view['radar'][j]=='?')==missing]
            hits = {j for j in sites if x.item['body'][j]==truth(x.key[0])[j]}
            used = {j for j in sites if x.answer['codes'][j]=='M'}
            p,l,m = len(hits),len(sites),len(used)
            hist = Counter({r:comb(p,r)*comb(l-p,m-r) for r in range(max(0,m+p-l),min(m,p)+1)})
            dist = combine(dist,hist)
            observed += len(hits&used)
            n += m
    print('selected bits',n,'correct vs reference, tails',moments(dist,observed))


if __name__=='__main__':
    data = audit(Path(sys.argv[1]).resolve(),int(sys.argv[2]))
    for loose in (False,True):
        rank_null(data,loose)
    within(data)
