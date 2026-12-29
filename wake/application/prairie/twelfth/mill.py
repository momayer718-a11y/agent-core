"""Once-per-turn comparison between two cycles of a rectangular plate."""
from collections import Counter
from itertools import combinations
from math import comb, gcd, lcm
from pathlib import Path
import json
import bare


def profiles():
    # Index into the first survey, retaining both nontrivial cycles.
    with Path(__file__).with_name('bare.jsonl').open(encoding='utf8') as f:
        for r in map(json.loads,f):
            if 'catalog' in r:
                continue
            n = r['n']
            for i,(s,(period,sizes)) in enumerate(zip(bare.shapes(n,n),r['data'],strict=True)):
                if len(sizes)==2 and sizes[0]>=2:
                    yield n,i,s,sizes


def layout(s):
    positions = [(y,x) for y,k in enumerate(s) for x in range(k)]
    return positions


def lanes(s):
    p = bare.turn(s)
    # p[dest] is the old index. Turn it into a forward map.
    forward = [0]*len(p)
    for j,i in enumerate(p):
        forward[i] = j
    remaining = set(range(len(p)))
    tracks = []
    while remaining:
        i = min(remaining)
        t = []
        while i in remaining:
            remaining.remove(i)
            t.append(i)
            i = forward[i]
        tracks.append(t)
    left,right = sorted(tracks,key=lambda x:(len(x),x[0]))
    return tuple(forward),left,right


def port(s,left,right):
    xy = layout(s)
    def adjacent(i,j):
        y,x = xy[i]
        v,u = xy[j]
        return abs(y-v)+abs(x-u)==1
    return min((i,j) for i in left for j in right if adjacent(i,j))


def tests(p,left,right,gate):
    a,b = len(left),len(right)
    lo,hi = gate
    goal = set(left)
    hist,bad = Counter(),Counter()
    late,blocked = None,None
    for src in combinations(range(a+b),a):
        light = set(src)
        last = 0
        for step in range(1,lcm(a,b)+1):
            light = {p[i] for i in light}
            if lo not in light and hi in light:
                last = step
                light.remove(hi)
                light.add(lo)
        if light==goal:
            hist[last] += 1
            if last==lcm(a,b) and late is None:
                late = src
        else:
            bad[last] += 1
            if blocked is None:
                blocked = src
    return dict(ok=sorted(hist.items()),fail=sorted(bad.items()),
                last=late,first_fail=blocked)


def survey():
    for n,i,s,sizes in profiles():
        p,left,right = lanes(s)
        a,b = len(left),len(right)
        if [a,b]!=sizes:
            raise ValueError('profile')
        gate = port(s,left,right)
        d = gcd(a,b)
        row = dict(n=n,index=i,shape=s,tracks=sizes,port=gate,d=d,
                   total=comb(n,a),predicted=comb(n//d,a//d)**d)
        if n<=12:
            sample = tests(p,left,right,gate)
            row['observed'] = sample
        yield row


if __name__=='__main__':
    for row in survey():
        print(json.dumps(row,separators=(',',':')))
