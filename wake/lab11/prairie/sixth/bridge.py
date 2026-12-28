"""Construct a fixed-scan ambiguity with integer combinations of return walks."""
from counts import components
from gates import network, travel
from opening import word
from pathlib import Path


def logs(g, start, route):
    log = [0]*18
    at = start
    for w in route:
        side = int(w == 'B')
        at, k, _ = g[at][side]
        log[16+side] += 1
        if k is not None:
            log[k] += 1
    return at, tuple(log)


def loops(g, hub, part):
    outward = travel(g, hub, 'plus')
    inward = {hub: ''}
    back = {v: [] for v in part}
    for v in sorted(part):
        for w, (u, *_rest) in zip('AB', g[v]):
            back[u].append((v,w))
    todo = [hub]
    for u in todo:
        for v, w in back[u]:
            if v not in inward:
                inward[v] = w+inward[u]
                todo.append(v)
    walks = set()
    for v in sorted(part):
        for w, (y, *_rest) in zip('AB',g[v]):
            walks.add(outward[v]+w+inward[y])
    unique = {}
    for path in sorted(walks, key=lambda p: (len(p),p)):
        end, log = logs(g, hub, path)
        assert end == hub
        unique.setdefault(log, path)
    return unique


def sub(x,y,k):
    return tuple(a-k*b for a,b in zip(x,y))


def fit(walks, target, unit):
    # Use only unit pivots. Failure to construct does not certify infeasibility.
    n = len(walks)
    rows = []
    for i, log in enumerate(walks):
        rows.append((log[:16]+tuple(k//8 for k in log[16:]),
                     tuple(int(j==i) for j in range(n))))
    assert all(k%8==0 for k in target[16:])
    rhs = target[:16]+tuple(k//8 for k in target[16:])
    solution = (0,)*n
    while any(rhs):
        options = [(sum(map(abs,c)),sum(map(abs,v)),i,j) for i,(v,c) in enumerate(rows)
                   for j,x in enumerate(v) if abs(x)==1]
        if not options:
            if unit or any(x%2 for x in rhs) or any(x%2 for v,c in rows for x in v):
                return None
            # Divide the remaining system only if both sides are even.
            rhs = tuple(x//2 for x in rhs)
            rows = [(tuple(x//2 for x in v),c) for v,c in rows]
            if not any(any(v) for v,c in rows):
                return None
            continue
        _,_,i,j = min(options)
        v,c = rows.pop(i)
        a = rhs[j]*v[j]
        rhs, solution = sub(rhs,v,a), sub(solution,c,-a)
        rows = [(sub(y,v,y[j]*v[j]),sub(z,c,y[j]*v[j])) if y[j] else (y,z)
                for y,z in rows]
    # Shorten using dependencies in the same loop list.
    costs = [len(p) for p in walks.values()]

    def cost(values):
        return sum(h*abs(m) for h,m in zip(costs,values))

    for _ in range(32):
        better = min((sub(solution,c,k) for v,c in rows if not any(v) for k in (-1,1)),
                     key=cost, default=solution)
        if cost(better) >= cost(solution):
            break
        solution = better
    return solution


def build(f, unit):
    g = network()
    start = (15,0,0)
    part = max(components(g), key=len)
    left, right = (travel(g, start, mode) for mode in ('plus','minus'))
    for hub in sorted(part, key=lambda v:(len(left[v])+len(right[v]),v))[:8]:
        base = left[hub], right[hub]
        x, y = (logs(g, start, p)[1] for p in base)
        walks = loops(g, hub, part)
        counts = fit(walks,sub(y,x,1),unit)
        if counts is None:
            print('miss',*hub,len(walks), file=f)
            continue
        routes = list(base)
        print('start',word(start[0],8),*start[1:],file=f)
        print('hub',word(hub[0],8),*hub[1:],len(walks),file=f)
        print('prefix',*base,file=f)
        for c,p in zip(counts,walks.values()):
            if c:
                routes[c<0] += p*abs(c)
                print('cycle',c,p,file=f)
        a,b = (logs(g, start, p) for p in routes)
        assert a == b
        print('counts',*a[1],file=f)
        for p in routes:
            print('schedule',p,file=f)
        return


if __name__ == '__main__':
    for name in ('unit','bridge'):
        with Path(name+'.txt').open('x') as f:
            build(f, name == 'unit')
