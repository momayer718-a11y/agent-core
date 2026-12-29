"""Two checks of the no-refusal game: interval ranks and invariant boxes."""
from collections import defaultdict,deque
from functools import lru_cache
from itertools import product
from check_words import rows,sizes,step


def possible(d):
    return product(*(range(g+1) for g in d))


def enabled(d,q):
    return sum(1<<i for i,x in enumerate(q) if x and q[i-1]<d[i-1])


@lru_cache(None)
def assignments(d):
    return [(q,sum(q),enabled(d,q)) for q in possible(d)]


def minimax(d,k,l):
    # For each possible hidden initialization allow at least one move.
    # Store the sets of valuations covered by a child as bit masks.
    if len(d)==1:
        return 'inf'
    choices = [(q,mask) for q,total,mask in assignments(d) if total in (k,l)]
    full = (1<<len(choices))-1
    support = [sum(1<<j for j,(q,e) in enumerate(choices) if e>>i&1)
               for i in range(len(d))]
    projections = []
    for i,g in enumerate(d):
        projections.append({(a,b):sum(1<<j for j,(q,e) in enumerate(choices) if a<=q[i]<=b)
                            for a in range(g+1) for b in range(a,g+1)})
    root = tuple((0,g) for g in d)
    parents = defaultdict(list)
    states = [root]
    seen = {root}
    outstanding = {}
    for u in states:
        domain = full
        for i,bounds in enumerate(u):
            domain &= projections[i][bounds]
        assert domain
        outstanding[u] = domain
        for i,cover in enumerate(support):
            if cover&domain:
                dest,a,b = step(d,u,i)
                if not a<=k<l<=b:
                    dest = None
                elif dest not in seen:
                    states.append(dest)
                    seen.add(dest)
                parents[dest].append((u,cover))
    # Propagate winning ranks outwards from a one-sided decision.
    todo = deque([(None,0)])
    while todo:
        child,t = todo.popleft()
        for u,cover in parents[child]:
            if not outstanding[u]:
                continue
            outstanding[u] &= ~cover
            if not outstanding[u]:
                if u==root:
                    return t+1
                todo.append((u,t+1))
    return 'inf'


def obstruction(d,k,l):
    if len(d)==1:
        return True
    if l-k>sum(d)-len(d):
        return False
    for e in product(*(range(1,g+1) for g in d)):
        h = tuple(a-b for a,b in zip(d,e))
        for p in range(max(1,l-sum(h)),min(k,sum(e)-1)+1):
            zs = [z for z in possible(h) if sum(z)+p in (k,l)]
            for a,total,mask in assignments(e):
                if total!=p:
                    continue
                if not any(enabled(d,tuple(x+y for x,y in zip(a,z)))==mask for z in zs):
                    break
            else:
                return True
    return False


def replay():
    strategies = defaultdict(dict)
    for row in rows('policy'):
        key = (int(row['n']),row['sensors'],int(row['K']),int(row['L']))
        block = {e:t for e,t in (p.split('>') for p in row['open_and_successor'].split())}
        strategies[key][row['state']] = int(row['remaining']),block
    for (n,s,k,l),plan in strategies.items():
        d = sizes(n,s)
        reached = set()
        for target,total in [('K',k),('L',l)]:
            pending = [(q,'0') for q in possible(d) if sum(q)==total]
            seen = set()
            while pending:
                q,node = pending.pop()
                if (q,node) in seen:
                    continue
                seen.add((q,node))
                reached.add(node)
                t,out = plan[node]
                legal = enabled(d,q)
                paths = 0
                for letter,dest in out.items():
                    i = s.index(letter)
                    if legal>>i&1:
                        paths += 1
                        if dest in ('K','L'):
                            assert dest==target
                            continue
                        assert plan[dest][0]<t
                        a = list(q)
                        a[i] -= 1
                        a[i-1] += 1
                        pending.append((tuple(a),dest))
                assert paths>0
        assert reached==set(plan)
    assert len(strategies)==2
    print('Executable policies, every starting allocation and response:',len(strategies))


def audit():
    data = rows('live')
    checked = {}
    for row in data:
        n,k,l = (int(row[key]) for key in ('n','K','L'))
        d = sizes(n,row['sensors'])
        canon = min(d[i:]+d[:i] for i in range(len(d)))
        key = (canon,k,l)
        if key not in checked:
            score = minimax(d,k,l)
            assert (score=='inf')==obstruction(d,k,l),(d,k,l,score)
            checked[key] = str(score)
        v = row['active']
        assert checked[key]==v
        if v!='inf':
            assert int(v)>=k+n-l
        if l-k>n-len(d):
            assert int(v)==k+n-l
        if l-k<max(d):
            assert v=='inf'
        assert row['passive']==('inf' if l-k<=n-len(d) else str(k*(n-l)+1))
    assert len(data)==4093
    print('Controller ranks and impossibility certificates:',len(data),len(checked))
    replay()


if __name__=='__main__':
    audit()
