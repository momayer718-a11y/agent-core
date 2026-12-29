"""Independent fixed-lifetime count. Traverse prefixes; union recent actual paths."""
from collections import Counter
from itertools import product
from calendar_check import lookup, orders, rows
from ruler import prefixes


def suffixes(paths):
    sets = []
    g = frozenset()
    for path in reversed(paths):
        g = g | path
        sets.append(g)
    return sets[::-1]


def check(n,m):
    blank = frozenset()
    ab = frozenset(('01',))
    jobs = orders(n)
    raw = list(product(jobs,repeat=m))
    insufficient = {word for word in raw if '01' not in lookup(n,frozenset(word))[1]}
    groups,claims = Counter(),Counter()

    def play(old,word,anchor=blank):
        used,price = [],[]
        fresh = blank
        for right,job in zip(old,word):
            route,cost = lookup(n,right | anchor | fresh)[0][job]
            fresh |= route
            used.append(route)
            price.append(cost)
        return fresh,used,price

    def repeat(spine,prior,p):
        back = lookup(n,spine)[0]['01'][0]
        ends,paths,price = play(suffixes(prior),p,back)
        graph = ends | back
        return lookup(n,graph)[1],price,paths,ends

    def when(paths,ends,f):
        carry = suffixes(paths)
        carry.append(blank)
        current = blank
        last = int('01' not in lookup(n,ends)[1])
        for j,job in enumerate(f,1):
            current |= lookup(n,current | carry[j-1])[0][job][0]
            if '01' not in lookup(n,current | carry[j])[1]:
                last = j+1
        return last

    def recover(old,word,used,g):
        i = len(word)
        if i==m:
            if word in insufficient and '01' in lookup(n,g)[1]:
                yield word,used,g
            return
        mapping = lookup(n,g | old[i])[0]
        for job in jobs:
            segment = mapping[job][0]
            yield from recover(old,word+(job,),used+(segment,),g | segment)

    for p,weight in prefixes(n,m):
        g,prior,_ = play([blank]*m,p,ab)
        if '01' in g:
            groups['unbroken'] += len(raw)*weight
            continue
        groups['fresh_enough'] += (len(raw)-len(insufficient))*weight
        old = suffixes(prior)
        for f,paths,end in recover(old,(),(),blank):
            groups['strict'] += weight
            end_c,paths_c,_ = play(old,f,ab)
            x,px,aa,ga = repeat(end,paths,p)
            y,py,bb,gb = repeat(end_c | ab,paths_c,p)
            if x!=y or px!=py:
                continue
            groups['matched'] += weight
            if aa==bb:
                groups['same'] += weight
                continue
            claims[when(aa,ga,f),when(bb,gb,f)] += weight

    first = next(z for z in rows('longer' if m==4 else 'first')
                 if (z['n'],z['m'])==(n,m))
    for name in ('unbroken','fresh_enough','strict'):
        assert groups[name]==first[name], (groups,first)
    reference = [z for z in rows('long_times' if m==4 else 'times')
                 if (z['n'],z['m'],z['gate'])==(n,m,3)]
    assert groups['matched']==sum(z['cases'] for z in reference)
    assert groups['same']==sum(z['same_routes'] for z in reference)
    assert claims==Counter({(z['experienced'],z['control']):z['cases']-z['same_routes']
                            for z in reference if z['cases']>z['same_routes']})
    return groups,claims


if __name__=='__main__':
    for n in (4,5,6):
        for m in (2,3,4):
            print(n,m,check(n,m),flush=True)
