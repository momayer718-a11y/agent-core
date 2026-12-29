"""Single-file simulator. The least significant bit belongs to switch zero."""
from collections import Counter
from itertools import product


def transition(n, tap, links, state, place):
    sink = n + int(tap >= 0)
    visited = steps = 0
    while place != sink:
        code = 1 << ((place << n) + state)
        if code & visited:
            return None, steps
        visited |= code
        if place == n:
            place = links[2*place + (state >> tap & 1)]
        else:
            dest = links[2*place + (state >> place & 1)]
            state ^= 1 << place
            place = dest
        steps += 1
    return state, steps


def analyze(n, tap, links):
    f = [[], []]
    cost = 0
    for x in range(2):
        for state in range(1 << n):
            t, steps = transition(n,tap,links,state,x)
            if t is None:
                return None, None
            f[x].append(t)
            cost = max(cost, steps)
    a, b = f
    seen = {0}
    stack = [0]
    for s in stack:
        for t in (a[s], b[s]):
            if t not in seen:
                stack.append(t)
                seen.add(t)
    immediate = b[a[0]] != a[b[0]]
    ordered = immediate or any(b[a[s]]!=a[b[s]] for s in seen)
    zero = {a[s] for s in seen}
    one = {b[s] for s in seen}
    last = zero.isdisjoint(one)
    local = last and any(len({s >> i & 1 for s in zero})==1 and
                         len({s >> i & 1 for s in one})==1 and
                         (a[0]^b[0]) >> i & 1 for i in range(n))
    end = {0}
    length = 0
    for j in range(1,n+1):
        end = {g[s] for g in f for s in end}
        if len(end)==1 << j:
            length = j
    return tuple(map(int, (immediate, ordered, last, local, length))), cost


def pattern(n, tap, links):
    if tap < 0:
        return -1,-1
    choices = set(links[2*n:])
    for _ in range(n):
        for j in tuple(choices):
            if j < n:
                choices.update(links[2*j:2*j+2])
    return int(tap in choices), int(n in choices)


def census(progress=False):
    results = ['n,readers,to_bit,returns,halts,immediate,ordered,last,local,whole,count,tap,links']
    minima = ['n,readers,last_count,best_cost,tap,links']
    for n in (2,3):
        for r in (0,1):
            count = Counter()
            examples = {}
            best = None
            m = n+r
            for tap in range(n) if r else [-1]:
                for links in product(range(m+1),repeat=2*m):
                    kind,cost = analyze(n,tap,links)
                    group = pattern(n,tap,links)
                    key = (*group,int(kind is not None),*(kind if kind else (-1,)*5))
                    count[key] += 1
                    if key not in examples:
                        examples[key] = (tap,links)
                    if kind and kind[2] and (best is None or cost < best[0]):
                        best = (cost,tap,links)
            if sum(count.values()) != (n if r else 1)*(m+1)**(2*m):
                raise ValueError('wiring count')
            for key in sorted(count):
                tap,links = examples[key]
                results.append(','.join(map(str,(n,r,*key,count[key],tap,''.join(map(str,links))))))
            total = sum(x for key,x in count.items() if key[5]==1)
            cost,tap,links = best or ('','',())
            minima.append(f"{n},{r},{total},{cost},{tap},{''.join(map(str,links))}")
            if progress:
                print(n,r,len(count),sum(count.values()),best,flush=True)
    return {'census':results,'minima':minima}


if __name__ == '__main__':
    from pathlib import Path
    for stem, rows in census(True).items():
        Path(stem+'.csv').write_text('\n'.join(rows)+'\n')
