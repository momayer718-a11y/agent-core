"""Independent phase and orbit checks. No import of the two sorter programs."""
from collections import Counter
from itertools import combinations,product
from math import comb,gcd,lcm,prod
from audit import check,rows,profiles,cycles,square,stroke


def layout(s):
    h,w = len(s),s[0]
    start = tuple(r*w+j for r,count in enumerate(s) for j in range(count))
    pos = start
    at = []
    for a in 'RDLU':
        pos = stroke(pos,a,h,w)
        at.append(pos)
    order = tuple(start.index(v) for v in pos)
    check(list(order)==square(s),'body route')
    A,B = sorted(cycles(order),key=lambda x:(len(x),min(x)))
    return start,at,order,sorted(A),sorted(B)


def near(u,v,w):
    a,b = divmod(u,w)
    x,y = divmod(v,w)
    return abs(a-x)+abs(b-y)==1


def period_pairs(p,port):
    # Move back one step on the cycles to see which tokens arrive next.
    i,j = port
    out = []
    while True:
        i,j = p.index(i),p.index(j)
        out.append((i,j))
        if (i,j)==port:
            return out


def cross_check(z,port,p,A,B):
    pairs = period_pairs(p,port)
    n,a,b = len(p),len(A),len(B)
    adj = {x:set() for x in A}
    for x,y in pairs:
        adj[x].add(y)
    # Rows of the incidence matrix are identical inside one phase class,
    # disjoint across classes.
    types = Counter(frozenset(v) for v in adj.values())
    d = len(types)
    check(d==z['d']==gcd(a,b) and len(pairs)==lcm(a,b),'orbit length')
    check(sum(map(len,types))==b and set().union(*types)==set(B),'cover')
    check(set(types.values())=={a//d} and all(len(v)==b//d for v in types),'balance')
    count = prod(comb(len(k)+c,c) for k,c in types.items())
    check(count==z['predicted'] and z['total']==comb(n,a),'phase census')
    if n>12:
        check('observed' not in z,'scope')
        return 0,0
    good,bad = Counter(),Counter()
    late,blocked = None,None
    for src in combinations(range(n),a):
        light = set(src)
        last = 0
        # Co-moving slots. The unlabelled plate does not need to be turned.
        for t,(i,j) in enumerate(pairs,1):
            if j in light and i not in light:
                light.symmetric_difference_update((i,j))
                last = t
        if light==set(A):
            good[last] += 1
            if last==len(pairs) and late is None:
                late = list(src)
        else:
            bad[last] += 1
            if blocked is None:
                blocked = list(src)
    ob = z['observed']
    check(good==dict(ob['ok']) and bad==dict(ob['fail']),'trial histogram')
    check(ob['last']==late and ob['first_fail']==blocked,'trial witness')
    check(sum(good.values())==count and max(good)==len(pairs),'latest')
    return sum(good.values()),sum(bad.values())


def evaluate(dest):
    # A deterministic graph on wrong pairs. None denotes repair.
    value = {None:0}
    for node in dest:
        trail = {}
        while node not in value and node not in trail:
            trail[node] = len(trail)
            node = dest[node]
        t = value.get(node,-1)
        for x in reversed(trail):
            if t>=0:
                t += 1
            value[x] = t
    return value


def single_row(A,B,p,contacts):
    # Follow a single heavy intruder in A and a single light intruder in B
    # separately. A crossing repairs them iff they both attend the same gate.
    heavy = {i:i for i in A}
    light = {i:i for i in B}
    fixed = set()
    for lo,hi in contacts:
        if lo in A and hi in A:
            for x,v in heavy.items():
                if v==lo:
                    heavy[x] = hi
        elif lo in B and hi in B:
            for x,v in light.items():
                if v==hi:
                    light[x] = lo
        else:
            check(lo in A and hi in B,'backward crossing')
            fixed.update(product([x for x,v in heavy.items() if v==lo],
                                 [x for x,v in light.items() if v==hi]))
    dest = {(x,y):None if (x,y) in fixed else (p[heavy[x]],p[light[y]])
            for x,y in product(A,B)}
    value = evaluate(dest)
    wrong = [v for v in dest if value[v]<0]
    if not wrong:
        longest = max(value.values())
        first = next(x for x in dest if value[x]==longest)
        return ['pass',0,longest,list(first)]
    path = {}
    cur = wrong[0]
    while cur not in path:
        path[cur] = len(path)
        cur = dest[cur]
    return ['trap',len(wrong),None,[*wrong[0],path[cur],len(path)-path[cur]]]


def simultaneous(s,port,start,at,A):
    # Each bit is an entire initial loading. Move physical columns of bits
    # then operate the comparator with OR (light end) and AND (heavy end).
    n = len(start)
    initial = list(combinations(range(n),len(A)))
    active = (1<<len(initial))-1
    pile = {x:0 for x in start}
    for bit,light in enumerate(initial):
        for k in light:
            pile[start[k]] |= 1<<bit
    goal = 1<<initial.index(tuple(A))
    successes = goal
    u,v = port
    for step in range(1,len(initial)+1):
        previous = start
        for pos in at:
            pile = {new:pile[old] for new,old in zip(pos,previous)}
            if u in pile and v in pile:
                pile[u],pile[v] = pile[u]|pile[v],pile[u]&pile[v]
            previous = pos
        good = active
        for k in A:
            good &= pile[start[k]]
        if not good & goal:
            return [0,None]
        check(good&successes==successes,'fixed set')
        if good==successes:
            # A longer first hitting time would give a state at this time.
            return [good.bit_count(),step-1]
        successes = good
    raise ValueError('unclosed small orbit')


def port_check(s,port,row,layout_data):
    start,at,p,A,B = layout_data
    x,y = port
    flagged,once,changes = 0,0,0
    light = set(A)
    contacts = []
    for step,pos in enumerate(at):
        if x not in pos or y not in pos:
            continue
        flagged += 1<<step
        i,j = pos.index(x),pos.index(y)
        contacts.append((i,j))
        if i in A and j in B and lcm(len(A),len(B))==len(A)*len(B):
            once += 1<<step
        if i not in light and j in light:
            light.symmetric_difference_update((i,j))
            changes += 1<<step
    check([flagged,once,changes]==row[:3],'phase roles')
    if light!=set(A):
        check(row[3:7]==['break',None,None,sum(1<<p[i] for i in light)],'target moves')
    else:
        check(changes==0,'steady but active')
        check(row[3:7]==single_row(A,B,p,contacts),'isolated errors')
    if len(p)<=12:
        measured = simultaneous(s,port,start,at,A)
        check(row[7:]==[measured],'exhaustive comparison')
        check((row[3]=='pass')==(measured[0]==comb(len(p),len(A))),'criterion')
    else:
        check(len(row)==7,'outside exhaustive sample')


def review():
    mfile,afile = rows('mill'),rows('always')
    counts = Counter()
    for n in range(2,37):
        for i,s in enumerate(profiles(n)):
            sizes = sorted(map(len,cycles(square(s))))
            if len(sizes)!=2 or min(sizes)<2:
                continue
            z,r = next(mfile),next(afile)
            check((z['n'],z['index'],z['shape'],z['tracks'])==(n,i,list(s),sizes),'index')
            check((r['n'],r['index'],r['shape'])==(n,i,list(s)),'full index')
            geometry = layout(s)
            start,at,p,A,B = geometry
            first = next((x,y) for x,y in product(A,B) if near(start[x],start[y],s[0]))
            gate = tuple(start[x] for x in first)
            check(list(first)==z['port'] and list(gate)==r['canonical'],'first port')
            yes,no = cross_check(z,first,p,A,B)
            coprime = z['d']==1
            counts['profiles'] += 1
            counts['universal'] += coprime
            counts['ok' if coprime else 'partial'] += yes
            counts['fail'] += no
            if n<=28:
                cells = range(len(s)*s[0])
                ports = ((x,y) for x,y in product(cells,repeat=2) if near(x,y,s[0]))
            else:
                ports = [gate]
            for port,row in zip(ports,r['rows'],strict=True):
                port_check(s,port,row,geometry)
                good = row[3]=='pass'
                if port==gate:
                    counts['original'] += good
                    counts['lost'] += coprime and not good
                    counts['gained'] += good and not coprime
                if n<=28:
                    counts[row[3]] += 1
                    counts['joint_only'] += good and row[1]==0
                    counts['kept_U'] += good and bool(row[1]&8)
                    counts['lost_U'] += not good and bool(row[1]&8)
                    counts['gained_U'] += good and not row[1]&8
                if n<=12:
                    counts['exhaustive'] += comb(n,len(A))
                    counts['small_ok'] += row[7][0]
                counts['all'] += 1
    check(next(mfile,None) is None and next(afile,None) is None,'extra sorter rows')
    return dict(counts)
