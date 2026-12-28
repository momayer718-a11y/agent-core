"""Test timing, column totals, closure under concatenation, and a one-cycle shock."""
from collections import Counter, defaultdict
from itertools import product
from cycles import start, period, dump
from dune import add, flash, blockers, replacements


def run(a,b,w,right):
    paths = [[],[]]
    for i in w:
        for h,out in zip((a,b),paths):
            out.append(add(h,i,right=right))
    shade = blockers(a,3) == [0] and a[3] > 0 and replacements(a,0,3) == []
    pre = min(b)
    u,v = flash(a),flash(b)
    loss = [x-y-z+t for x,y,z,t in zip(a,b,u,v)]
    return u,v,paths,loss,pre,shade


def analyze(a,b,w,right):
    label,j,p,lift,at = period(a.copy(),b.copy(),w,right)
    if label != 'live':
        return [label,at,False,False,0,False],None
    for _ in range(j):
        a,b = run(a,b,w,right)[:2]
    anchor = tuple(a+b)
    mobile = True
    renewal = False
    x,y = [],[]
    loss = [0]*6
    for _ in range(p):
        a,b,(u,v),delta,low,shade = run(a,b,w,right)
        mobile &= low > 0
        renewal |= shade
        x.append(u)
        y.append(v)
        loss = [s+t for s,t in zip(loss,delta)]
    assert tuple(i-lift for i in a+b) == anchor
    assert loss == [sum(u.count(i)-v.count(i) for u,v in zip(x,y)) for i in range(6)]
    phase = any(x[k:]+x[:k] == y for k in range(p))
    flux = any(loss)
    assert not (phase and flux)
    key = tuple(i-min(anchor) for i in anchor) if mobile else anchor
    group = right,len(w),p,lift,mobile,key
    return ['live',at,phase,flux,loss[0],renewal],(group,anchor,j)


def score(info):
    return 2 if info[4] else int(info[1])


def keypair(groups):
    # Groups have been filled in lexical order. For a fixed predicate, if
    # two multisets differ then one also differs from the first eligible one.
    best = {}
    ng = Counter()
    for group,items in groups.items():
        right,m,p,lift,mobile,key = group
        for level in (2,1,0):
            first = {}
            found = []
            for w,info,anchor,j in items:
                if score(info)<level:
                    continue
                sign = (info[4]>0)-(info[4]<0) if level==2 else 0
                entry = w,anchor,j,info[4]
                if sign not in first:
                    first[sign] = entry
                elif sorted(first[sign][0]) != sorted(w):
                    found.append((first[sign],entry))
            if found:
                ng[right,level] += 1
                l,r = min(found)
                pick = (right,m,l[0],r[0],group,l,r)
                if level not in best or pick < best[level]:
                    best[level] = pick
    level = max(best)
    _,_,_,_,group,l,r = best[level]
    return level,group,l,r,[[*k,v] for k,v in sorted(ng.items())]


def hist(c):
    return [[*k,v] for k,v in sorted(c.items())]


def experiment():
    groups = defaultdict(list)
    results = []
    for right in (False,True):
        for m in (4,5,6):
            counts = Counter()
            fair = Counter()
            for w in product(range(6),repeat=m):
                info,state = analyze(*start([3,1,0,1,2,2]),w,right)
                counts[tuple(info)] += 1
                if len(set(w))==6:
                    fair[tuple(info)] += 1
                if state:
                    group,anchor,j = state
                    groups[group].append((w,info,anchor,j))
            results.append([right,m,hist(counts),hist(fair)])
    level,group,l,r,ng = keypair(groups)
    right,m,p,lift,mobile,key = group
    w,anchor,j,net = l
    shock = Counter()
    examples = {}
    for z in product(range(6),repeat=m):
        a,b = run(list(anchor[:6]),list(anchor[6:]),z,right)[:2]
        info,_ = analyze(a,b,w,right)
        k = (info[0],info[1],info[4])
        shock[k] += 1
        examples.setdefault(k,z)
    return results + [[level,group,l,r,ng],[[*k,v,examples[k]] for k,v in sorted(shock.items())]]


if __name__ == '__main__':
    for row in experiment():
        dump(row)
