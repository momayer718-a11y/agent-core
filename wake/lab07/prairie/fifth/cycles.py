"""Finite-state counterexample search and periodic continuation certificates."""
from collections import Counter
from itertools import product
import json
from boundary import beam, slide, strong, check
from dune import flash, add


def bypass(right):
    h = [2,3,1,0,1,0,0]
    a = beam(h)
    b = a.copy()
    b[4] -= 1
    frontier = {(tuple(a),tuple(b)):''}
    seen = set(frontier)
    total = 0
    layers = []
    for _ in range(20):
        width = 6*len(frontier)
        if total+width > 600000 or not width:
            break
        total += width
        nxt = {}
        stats = [0]*5
        witness = None
        for (a,b),path in frontier.items():
            for i in range(6):
                word = path + ('S' if i==5 else str(i))
                if i == 5:
                    u,v = beam(a),beam(b)
                    x = y = None
                else:
                    u,v = list(a),list(b)
                    x,y = slide(u,i,right),slide(v,i,right)
                check(u,v,True)
                node = (tuple(u),tuple(v))
                if x != y and y == 1:
                    stats[0] += 1
                    witness = witness or word
                elif x != y and x == 1:
                    stats[1] += 1
                elif u == v:
                    stats[2] += 1
                elif node in seen:
                    stats[3] += 1
                else:
                    seen.add(node)
                    stats[4] += 1
                    nxt[node] = word
        layers.append([width,*stats,witness])
        frontier = nxt
        if witness:
            break
    return layers


def beds():
    for h in product(range(10), repeat=6):
        if sum(h) == 9 and all(abs(h[i]-h[i-1])<=2 for i in range(6)):
            if (0,3) in strong(list(h)):
                v = [0]*6
                for z in range(max(h)):
                    for j in range(6):
                        if h[j] > z:
                            assert add(v,j) == j
                assert tuple(v) == h
                yield h


def start(h):
    a = flash(h)
    b = a.copy()
    b[3] -= 1
    return a,b


def period(a,b,word,right=False,limit=96):
    # Stop on first certificate. Prefer the most recent matching origin.
    exact = {}
    shapes = {}
    effects = []
    for k in range(limit+1):
        if a == b:
            return ('merge',k,0,0,0)
        state = tuple(a+b)
        shape = tuple(x-b[0] for x in state)
        if state in exact:
            j,lift = exact[state],0
        elif shape in shapes and b[0] > shapes[shape][1]:
            j,z = shapes[shape]
            lift = b[0]-z
        else:
            if k == limit:
                return ('unknown',k,0,0,0)
            exact[state] = k
            shapes[shape] = k,b[0]
            effect = 0
            for i in word:
                x,y = add(a,i,right=right),add(b,i,right=right)
                if x != y:
                    effect = max(effect,2 if 0 in (x,y) else 1)
            effects.append(effect)
            if min(b) == 0:
                shapes.clear()
            a,b = flash(a),flash(b)
            check(a,b,False)
            continue
        event = max(effects[j:])
        label = 'layer' if sum(a)-sum(b) == len(a) else ('live' if event else 'quiet')
        return (label,j,k-j,lift,int(event==2))


def census(h,m,right=False):
    hist = Counter()
    examples = {}
    for word in product(range(6),repeat=m):
        outcome = period(*start(h),word,right)
        hist[outcome] += 1
        examples.setdefault((outcome[0],outcome[-1]),word)
    return [h,m,[[*key,v] for key,v in sorted(hist.items())],
            [[*key,v] for key,v in sorted(examples.items())]]


def dump(row):
    print(json.dumps(row,separators=(',',':')),flush=True)


if __name__ == '__main__':
    for tie in (False,True):
        dump(bypass(tie))
    domain = list(beds())
    dump(domain)
    for h in domain[:12]:
        for size in (4,5,6):
            dump(census(h,size))
