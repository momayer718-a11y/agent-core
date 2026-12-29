"""Four rooms. Work in the coordinates of the current pointer in room 0."""
from collections import defaultdict, deque
from itertools import product
from math import comb

CHAIN = ((0,1),(1,0),(1,2),(2,1),(2,3),(3,2))
RULES = ('brake','free','hold','both','cut')
CHECKS = (0,16,64,256,1024)


def csv_text(rows):
    return ''.join(','.join(map(str,row))+'\n' for row in rows)


def coords(q):
    return [(0,*u) for u in product(range(2*q),repeat=3)]


def encode(q, state):
    a,d = state[0]
    index = 0
    for p,r in state[1:]:
        index = index*(2*q)+2*((p-a)*d % q)+int(r!=d)
    return index


def step(q, row, edge, rule='brake', shift=0, invert=True):
    x,y = edge
    pointers = [(i//2,1-2*(i%2)) for i in row]
    hit = row[x]//2 != row[y]//2 and rule!='free'
    hit &= not (rule=='cut' and x+y==3)
    out = []
    for k,(p,d) in enumerate(pointers):
        if hit and (k==y or rule=='both' and k==x):
            out.append(((p+shift*d)%q, -d if invert and rule!='hold' else d))
        else:
            out.append(((p+d)%q,d))
    return encode(q,out)


def graph(q,rule):
    return [tuple(step(q,row,e,rule) for e in CHAIN) for row in coords(q)]


def reverse(adj):
    rev = [[] for _ in adj]
    for i,row in enumerate(adj):
        for j in row:
            rev[j].append(i)
    return rev


def ancestors(nodes,rev):
    seen = set(nodes)
    queue = deque(seen)
    while queue:
        for i in rev[queue.popleft()]:
            if i not in seen:
                queue.append(i)
                seen.add(i)
    return seen


def components(adj):
    # Finish times on the full graph; second pass on its transpose.
    rev = reverse(adj)
    stack,order,seen = [],[],set()
    for i in range(len(adj)):
        stack.append(i)
        while stack:
            j = stack.pop()
            if j<0:
                order.append(~j)
            elif j not in seen:
                seen.add(j)
                stack.append(~j)
                stack.extend(adj[j])
    tag = [-1]*len(adj)
    for i in reversed(order):
        if tag[i]!=-1:
            continue
        tag[i] = i
        stack = [i]
        group = []
        while stack:
            j = stack.pop()
            group.append(j)
            for k in rev[j]:
                if tag[k]==-1:
                    tag[k] = i
                    stack.append(k)
        low = min(group)
        for j in group:
            tag[j] = low
    sizes = defaultdict(int)
    exits = set()
    for i,row in enumerate(adj):
        sizes[tag[i]] += 1
        if any(tag[j]!=tag[i] for j in row):
            exits.add(tag[i])
    closed = set(sizes)-exits
    assert all(t in sizes for t in tag)
    return tag,sizes,closed,rev


def status(adj):
    tag,sizes,closed,rev = components(adj)
    assert set(adj[0])=={0} and 0 in closed and sizes[0]==1
    possible = ancestors([0],rev)
    can_fail = ancestors(closed-{0},rev)
    assert possible | can_fail == set(range(len(adj)))
    outcome = ''.join('N' if i not in possible else 'M' if i in can_fail else 'Y'
                      for i in range(len(adj)))
    return tag,sizes,closed,outcome


def at_times(q,adj):
    # Each destination receives its mass from all six equally likely draws.
    rev = reverse(adj)
    n = len(adj)
    mass = [1]*n
    samples = []
    for t in range(max(CHECKS)+1):
        if t in CHECKS:
            den = n*6**t
            assert sum(mass)==den
            full = sum(mass[::2*q])
            once = full+sum(mass[1::2*q])
            samples.append((t,den,once,full,full-mass[0],mass[0]))
        if t!=max(CHECKS):
            mass = [sum(mass[i] for i in before) for before in rev]
    return samples


def census():
    finite = [('q','rule','ticks','total','end_now','end_all','end_only','network')]
    classes = [('q','rule','raw','relative','scc','closed','sure','mixed','never','first_never')]
    motions = [('q','rule','state','label','closed','outcome','e01','e10','e12','e21','e23','e32')]
    for q in range(3,7):
        for rule in RULES:
            adj = graph(q,rule)
            tag,sizes,closed,flags = status(adj)
            classes.append((q,rule,(2*q)**4,len(adj),len(sizes),len(closed),
                            *(flags.count(c) for c in 'YMN'),flags.find('N')))
            motions.extend((q,rule,i,tag[i],int(tag[i] in closed),flags[i],*row)
                           for i,row in enumerate(adj))
            finite.extend((q,rule,*s) for s in at_times(q,adj))
    return tuple(map(csv_text,(finite,classes,motions)))


if __name__=='__main__':
    from pathlib import Path
    for name,data in zip(('counts','classes','states'),census(),strict=True):
        print(name,len(data))
        Path(name+'.csv').write_text(data)
