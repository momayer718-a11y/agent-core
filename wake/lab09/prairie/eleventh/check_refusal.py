"""Independent count formulae and a separate minimax calculation by budgets."""
from itertools import product
from check_words import rows


def test_steps(d,a,b,c):
    if c:
        assert a==b==d
        return 1,3*((d-c)//2)+2*((d-c)%2)
    x = min(a,b,d//2)
    if x==a:
        return 1,3*x
    if x==b:
        return 0,3*x+1
    return 1,3*x+2


def remaining_cost(d,A,B,C,r):
    h = d//2
    if r<=h:
        if A==0:
            return 0,0,1
        if B<=h:
            return 0,2*B+1,1
        return 1,2*min(h+1,d-C),int(d-C<=h)
    if not A:
        return 0,0,1
    if r<d and B==d:
        return 1,1,1
    level = 3*h+2-r
    return int(A>=level),min(A,level)+int(r<d),int(A<level)


def metrics(d,a,b,c):
    s = min(d-a,b)
    r = min(c,d-b+s)
    A,B,C = a+s,b-s+r,c-r
    direction,t = test_steps(d,A,B,C)
    yield 'short',direction,t+s+r,3
    direction,t,f = remaining_cost(d,A,B,C,r)
    yield 'sized',direction,t+s+r,2+f
    k = a+b+c
    U,V,W = min(k,d),min(d,max(0,k-d)),max(k-2*d,0)
    direction,t = test_steps(d,U,V,W)
    assert direction==int(2*k>3*d)
    for name,count in [('serial',4),('group',2)]:
        yield name,direction,t+(U-a)+(c-W),count


def formulas():
    numbers = {(int(row['d']),row['program']):row for row in rows('refusal')}
    totals = failures = 0
    for d in range(1,32,2):
        h = d//2
        stats = {k:[0,0,0,0,0] for k in ('short','sized','group','serial')}
        first = {}
        slow = {}
        for q in product(range(d+1),repeat=3):
            if sum(q) in (0,3*d):
                continue
            totals += 1
            side = int(sum(q)*2>3*d)
            for name,guess,t,f in metrics(d,*q):
                z = stats[name]
                if side!=guess:
                    z[side] += 1
                    first.setdefault(name,' '.join(map(str,q)))
                if t+f>z[2]:
                    slow[name] = ' '.join(map(str,q))
                z[2:] = max(z[2],t+f),max(z[3],t),max(z[4],f)
        assert stats['short'][0]==(8*h**3+27*h*h+31*h+6)//6
        failures += stats['short'][0]
        for name,z in stats.items():
            r = numbers.pop((d,name))
            assert int(r['allocations'])==(d+1)**3-2 and int(r['cap_hits'])==0
            assert [int(r[f]) for f in ('wrong_low','wrong_high','max_commands',
                                        'max_success','max_refusals')]==z
            assert (r['first_error'],r['slow_start'])==(first.get(name,'-'),slow[name])
            if name=='short':
                assert r['error_trace']=='1- 2+ 2- 0-'
    assert not numbers and (totals,failures)==(147936,25416)
    print('Refusal programs, arithmetic check:',totals,failures)


def reach(d):
    # First close under single requests. Group rejection amounts to several
    # rejections on a state that does not move, so this also covers groups.
    first = frozenset(q for q in product(range(d+1),repeat=3) if 0<sum(q)<3*d)
    low = frozenset(q for q in first if 2*sum(q)<3*d)
    def target(q,i):
        u = list(q)
        if u[i] and u[i-1]<d:
            u[i] -= 1
            u[i-1] += 1
            return tuple(u)
    movement = {(q,i):target(q,i) for q in first for i in range(3)}
    nodes = [first]
    ids = {first:0}
    def identify(s,register):
        if not s:
            return -2
        if not (s&low and s-low):
            return -1
        if s not in ids:
            assert register
            ids[s] = len(nodes)
            nodes.append(s)
        return ids[s]
    graph = []
    for s in nodes:
        hits = []
        misses = []
        for i in range(3):
            z = frozenset(movement[q,i] for q in s)-{None}
            misses.append(frozenset(q for q in s if movement[q,i] is None))
            hits.append(identify(z,True))
            identify(misses[-1],True)
        graph.append((hits,misses))
    result = []
    for hits,misses in graph:
        actions = []
        for m in (1,2,4,3,5,6,7):
            ix = [j for j in range(3) if m>>j&1]
            fail = identify(frozenset.intersection(*(misses[j] for j in ix)),False)
            actions.append(([hits[j] for j in ix if hits[j]>=0],fail))
        result.append(actions)
    return result


def budget(graph,commands):
    # At fixed budget resolve finite successful paths from their last action
    # backwards. A nonempty refusal branch requires the previous budget.
    eligible = set()
    for cap in range(5):
        win = eligible.copy()
        pending = [(i,[hit for hit,miss in choices[:commands] if miss==-2 or
                       (cap and (miss==-1 or miss in eligible))])
                   for i,choices in enumerate(graph) if i not in win]
        while True:
            fresh = {i for i,opts in pending if i not in win and
                     any(all(j in win for j in hit) for hit in opts)}
            if not fresh:
                break
            win.update(fresh)
        if 0 in win:
            return cap
        eligible = win
    raise AssertionError('no finite policy within the analytical upper bound')


def audit():
    formulas()
    records = rows('minimax')
    for d in (1,3,5):
        graph = reach(d)
        for case,c in [('single',3),('group',7)]:
            row = records.pop(0)
            assert (row['interface'],int(row['d']),row['status'])==(case,d,'done')
            assert len(graph)==int(row['ambiguous'])==int(row['commands_examined'])//c
            value = budget(graph,c)
            assert value==int(row['min_worst_refusals'])==(3 if c==3 else 2*(d>1))
    assert not records
    print('Refusal minima checked by finite-success reachability at each budget.')


if __name__=='__main__':
    audit()
