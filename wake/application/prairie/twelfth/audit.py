"""Separate checks for the first three tables. Only standard-library imports."""
import json
from collections import deque
from itertools import combinations
from math import factorial, lcm, prod
from pathlib import Path

HERE = Path(__file__).resolve().parent
KEYS = 'LRUD'


def check(x, label):
    if not x:
        raise ValueError(label)


def rows(name):
    with (HERE/(name+'.jsonl')).open(encoding='utf8') as file:
        yield from map(json.loads,file)


def profiles(n):
    # Descending partitions by moving the last non-unit and redistributing.
    s = [n]
    result = []
    while s:
        result.append(tuple(s))
        rest = 1
        while s and s[-1]==1:
            s.pop()
            rest += 1
        if not s:
            break
        s[-1] -= 1
        top = s[-1]
        while rest:
            t = min(rest,top)
            s.append(t)
            rest -= t
    return reversed(result)


def cycles(p):
    seen = set()
    ans = []
    for i in range(len(p)):
        if i in seen:
            continue
        track = []
        while i not in seen:
            track.append(i)
            seen.add(i)
            i = p[i]
        ans.append(track)
    return ans


def square(shape):
    # Change corner twice (horizontal, then vertical), then square.
    total = 0
    offset, height = [], [0]*shape[0]
    for count in shape:
        offset.append(total)
        total += count
        for col in range(count):
            height[col] += 1
    r = [offset[height[j]-1-y]+j
         for y,w in enumerate(shape) for j in reversed(range(w))]
    return [r[x] for x in r]


def bare_check():
    data = rows('bare')
    totals = [0]*4
    sizes = sorted(((h,w) for h in (2,3,4) for w in (2,3,4)),
                   key=lambda hw:(prod(hw),hw))
    for h,w in sizes:
        for n in range(2,h*w):
            z = next(data)
            check((h,w,n)==(z['rows'],z['cols'],z['n']),'dimensions')
            for s,j in zip(combinations(range(h*w),n),z['data'],strict=True):
                # A corner exists iff the row interval test passes and
                # the row widths are monotone including empty rows.
                widths = [0]*h
                masks = [0]*h
                for pos in s:
                    y,x = divmod(pos,w)
                    widths[y] += 1
                    masks[y] |= 1<<x
                d,trans = 1,False
                order = sorted(widths)
                if widths==order or widths==order[::-1]:
                    if any(all(b==((1<<k)-1)<<(w-k if right else 0)
                               for k,b in zip(widths,masks)) for right in (0,1)):
                        parts = [i for i in reversed(order) if i]
                        cs = cycles(square(parts))
                        d,trans = lcm(*map(len,cs)),len(cs)==1
                check(z['catalog'][j]==[d,trans,0,False,True,True],'corners')
                totals[0] += 1
                totals[1] += trans
                totals[2] += d==1
    for n in range(2,37):
        z = next(data)
        check(z['n']==n,'profile n')
        for s,line in zip(profiles(n),z['data'],strict=True):
            sizes = sorted(map(len,cycles(square(s))))
            check(line==[lcm(*sizes),sizes],'profile')
            totals[3] += 1
    check(next(data,None) is None,'unexpected row')
    check(totals==[74797,116,74293,99131],'first counts')
    return totals


def stroke(pieces,letter,h,w,block=-1):
    # Move one piece at a time, one empty cell at a time.
    delta = dict(L=-1,R=1,U=-w,D=w)[letter]
    occupied = set(pieces)
    occupied.add(block)
    positions = list(pieces)
    for i in sorted(range(len(pieces)),key=pieces.__getitem__,reverse=delta>0):
        point = pieces[i]
        occupied.remove(point)
        while True:
            v = point + delta
            if v<0 or v>=h*w or v in occupied:
                break
            if abs(delta)==1 and point//w!=v//w:
                break
            point = v
        positions[i] = point
        occupied.add(point)
    return tuple(positions)


def action(x,y):
    return tuple(y[i] for i in x)


def inverse(p):
    return tuple(sorted(range(len(p)),key=p.__getitem__))


def odd(p):
    return sum(a>b for i,a in enumerate(p) for b in p[i+1:])%2


def orbit_steps(group,n):
    # Recursive orbit / Schreier construction for the residual small cases.
    one = tuple(range(n))
    def recurse(gens,i):
        if not gens:
            return [1]*(n-i)
        moves = sorted(gens)
        tree = {i:one}
        queue = [i]
        for u in queue:
            for g in moves:
                v = g[u]
                if v not in tree:
                    tree[v] = action(tree[u],g)
                    queue.append(v)
        backward = {u:inverse(x) for u,x in tree.items()}
        fixed = set()
        for u in tree:
            for g in moves:
                x = action(action(tree[u],g),backward[g[u]])
                if x!=one:
                    fixed.add(x)
        return [len(tree)] + recurse(fixed,i+1)
    # For large orbits use a small certificate before recursive enumeration.
    support = {i for i in range(n) if any(p[i]!=i for p in group)}
    if len(support)>=8:
        # Find a pure 3-cycle or a transposition. Grow the union of
        # overlapping translated supports, which yields all even moves.
        seeds = sorted(group)
        test = set(seeds)
        test.update(action(x,y) for x in seeds for y in seeds)
        for q in sorted(test):
            pieces = cycles(q)
            for a in pieces:
                if len(a) not in (2,3):
                    continue
                k = lcm(*(len(c) for c in pieces if c!=a))
                if k%len(a)==0:
                    continue
                frontier = [frozenset(a)]
                seen = set(frontier)
                for src in frontier:
                    for g in seeds:
                        nxt = frozenset(g[x] for x in src)
                        if nxt not in seen:
                            seen.add(nxt)
                            frontier.append(nxt)
                covered = set(a)
                while True:
                    old = len(covered)
                    for cell in seen:
                        if covered.intersection(cell):
                            covered.update(cell)
                    if len(covered)==old:
                        break
                if covered==support:
                    even_only = not any(map(odd,seeds))
                    remaining = len(support)
                    ans = []
                    for i in range(n):
                        if i in support:
                            ans.append(1 if remaining==2 and even_only else remaining)
                            remaining -= 1
                        else:
                            ans.append(1)
                    return ans
    return recurse(group,0)


def loops(h,w,b,pin):
    free = set(range(h*w))-{pin}
    n = len(free)-b
    one = tuple(range(n))
    roots = list(combinations(sorted(free),b))
    arcs = {}
    incoming = {u:[] for u in roots}
    for u in roots:
        src = tuple(sorted(free-set(u)))
        arcs[u] = []
        for a in KEYS:
            new = stroke(src,a,h,w,pin)
            dst = tuple(sorted(free-set(new)))
            order = sorted(new)
            p = tuple(order.index(i) for i in new)
            arcs[u].append((dst,p))
            incoming[dst].append((u,p))
    done = {}
    for u in roots:
        if u in done:
            continue
        # Compose actual outward and homeward paths, no formal inverse edges.
        outward,home = {u:one},{u:one}
        for travel,links in ((outward,arcs),(home,incoming)):
            q = [u]
            for v in q:
                for z,g in links[v]:
                    if z not in travel:
                        travel[z] = (action(travel[v],g) if travel is outward
                                     else action(g,travel[v]))
                        q.append(z)
        comp = outward.keys() & home.keys()
        generators = {action(action(outward[v],edge),home[z])
                      for v in comp for z,edge in arcs[v] if z in comp}-{one}
        levels = orbit_steps(generators,n)
        full = prod(levels)==factorial(n)
        sign = any(map(odd,generators))
        even = full or (not sign and prod(levels)*2==factorial(n))
        record = [prod(levels),levels[0]==n,sign,even,full,levels]
        for v in comp:
            done[v] = record
    return [done[u] for u in roots]


def pin_check():
    summary = [[0]*6 for _ in range(2)]
    data = rows('pin')
    for size in range(6,17):
        for h in range(2,7):
            w = size//h
            if h*w!=size or not 2<=w<=6:
                continue
            for b in (1,2):
                z = next(data)
                check((h,w,b,size-b-1)==(z['h'],z['w'],z['b'],z['n']),'pin shape')
                for pin,d in zip(range(size),z['data'],strict=True):
                    for line,j in zip(loops(h,w,b,pin),d,strict=True):
                        check(z['catalog'][j]==line,'different group')
                        for i,v in enumerate([1,line[0]==1]+line[1:5]):
                            summary[b-1][i] += v
    check(next(data,None) is None,'unexpected pin row')
    check(summary==[[1612,808,144,0,140,0],[8478,7038,756,756,736,736]],'pin counts')
    return summary


def perform(m,word):
    src = tuple(range(3,3*m))
    x = src
    for a in word:
        x = stroke(x,a,3,m,1)
    check(sorted(x)==list(src),'board did not reset')
    return tuple(i-3 for i in x)


def by_formula(m):
    # Slot labels T3,...; M0,...; B0,...
    n = 3*m-3
    top = list(range(m-3))
    mid = list(range(m-3,2*m-3))
    low = list(range(2*m-3,n))
    def perm(*sets):
        p = list(range(n))
        for s in sets:
            for u,v in zip(s,s[1:]+s[:1]):
                p[u] = v
        return p
    return [perm([mid[0],mid[1],low[0]],[mid[-1],low[-1]]),
            perm([mid[1]]+low[1:]+mid[-2:1:-1]),
            perm(top+mid[:1:-1],[mid[1],low[1],low[2]])]


def strip_check(compiler):
    import re
    data = rows('strip')
    for m in range(3,11):
        row = next(data)
        for w,sizes in row['screen'].items():
            check(sorted(map(len,cycles(perform(m,w))))==sizes,'candidate')
    result = next(data)
    src = tuple(range(3,9))
    dist = {src:0}
    q = deque([src])
    while q:
        x = q.popleft()
        for a in reversed(KEYS):
            v = stroke(x,a,3,3,1)
            if v not in dist:
                dist[v] = dist[x]+1
                q.append(v)
    check(len(dist)==result['visited']==8640,'reach')
    for (i,j),(pair,w) in zip(combinations(range(6),2),result['swaps'],strict=True):
        dst = list(src)
        dst[i],dst[j] = dst[j],dst[i]
        check([i,j]==pair and dist[tuple(dst)]==len(w),'shortest')
        check(tuple(p+3 for p in perform(3,w))==tuple(dst),'shortest witness')
    labels = ['LURDRULDRD','LURDLDR','URDLDR']
    parser = re.compile('|'.join('(?:'+w+')+' for w in labels))
    total = 0
    for m in range(3,33):
        row = next(data)
        n = 3*m-3
        direct = [list(perform(m,w)) for w in labels]
        check(by_formula(m)==row['xyz']==direct,'displacement')
        check(row['width']==m and row['edges']==n-1,'strip shape')
        powers = {"":tuple(range(n))}
        orders = {}
        for w,perm in zip(labels,direct):
            x = tuple(range(n))
            orders[w] = lcm(*map(len,cycles(perm)))
            for k in range(1,orders[w]+1):
                x = action(x,perm)
                powers[w*k] = x
        # Reparse the actual output of the compiler, including repeated runs.
        # Independent of its edge choice or its own assembly of effects.
        memo = {}
        hist, longest = {},[-1]
        for i,j in combinations(range(n),2):
            word = compiler(m,i,j)
            left = 0
            actual = tuple(range(n))
            for part in parser.finditer(word):
                check(part.start()==left,'unparsed stroke')
                left = part.end()
                unit = part.group()
                if unit not in powers:
                    if unit not in memo:
                        w = next(label for label in labels if unit.startswith(label))
                        memo[unit] = powers[w*((len(unit)//len(w))%orders[w])]
                    effect = memo[unit]
                else:
                    effect = powers[unit]
                actual = tuple(map(effect.__getitem__,actual))
            want = list(range(n))
            want[i],want[j] = j,i
            check(left==len(word) and list(actual)==want,'pair compiler')
            hist[left] = hist.get(left,0)+1
            if left>longest[0]:
                longest = [left,i,j]
        check(longest==row['longest'] and hist==dict(row['costs']),'lengths')
        check(sum(hist.values())==row['pairs'],'pair count')
        total += row['pairs']
    check(next(data,None) is None and total==46125,'strip totals')
    return total
