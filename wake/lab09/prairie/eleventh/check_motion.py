"""Independent audits by block updates, and by pulling every state back from a cycle."""
from collections import defaultdict,deque,Counter
from itertools import product
from check_words import rows


def schedule(d,q):
    # Initial post Q is port 1. The tuple is rooted here, hence B,C,A.
    b,c,a = q
    k = a+b+c
    f = min(b,d-a)
    g = min(c,d-b+f)
    h = min(b-f+g,d-a-f)
    for name,i,t in [('Q',0,f),('R',1,g),('S',0,h)]:
        for _ in range(t):
            yield name,i,True
        yield name,i,False
    if 2*k<3*d:
        t = 1+3*max(0,k-d)
    else:
        free = min(d,3*d-k)
        t = 3*(free//2)+2*(free%2)
    for j in range(t+1):
        yield 'UVW'[j%3],(2,0,2)[j%3],j<t


def fixed(d,k):
    if 2*k<3*d:
        a = 1+2*max(0,k-d)
        return (k-a,0,a),k
    empty = min(d,3*d-k)
    a = d-empty//2
    return (d,a,k-d-a),3*d-k+3*((empty+1)//2)


def routing(name,yes,turn):
    # Return destination and each traversed link's sign.
    if not yes:
        if name in 'UVW':
            return 'Q',(1,1)
        return {'Q':'R','R':'S','S':'U'}[name],(1 if name=='Q' else -1,)
    if name in 'UV':
        s = 1 if name=='U' else -1
        return ('V' if s==1 else 'W'),(s,)+((s if turn else -s),)*3
    return ('U' if name=='W' else name),(1,-1)


def cycle(d,k,turn):
    start,count = fixed(d,k)
    vals = list(start)
    u = 0
    path = []
    expected = 'Q'
    net = wins = 0
    for phase,i,ok in schedule(d,start):
        assert u==i and phase==expected
        assert (vals[u]>0 and vals[u-1]<d)==ok
        path.append((tuple(vals[u:]+vals[:u]),phase,0))
        if ok:
            wins += 1
            vals[u] -= 1
            vals[u-1] += 1
        expected,steps = routing(phase,ok,turn)
        for j,v in enumerate(steps,1):
            net += v
            u = (u+v)%3
            if j<len(steps):
                path.append((tuple(vals[u:]+vals[:u]),expected,sum(steps[j:])))
    assert tuple(vals[u:]+vals[:u])==start and expected=='Q'
    assert wins==count and len(path)==len(set(path))
    assert net==(1 if 2*k>3*d else (5 if turn else -1))
    return path,net,wins


def ancestors(turn):
    rules = defaultdict(list)
    for x in 'QRSUVW':
        for good in (True,False):
            y,walk = routing(x,good,turn)
            rules[y,sum(walk[1:])].append((walk[0],x,good))
    return rules


def basin(d,path,rules):
    # Expand PREDECESSORS only. A possible predecessor is either on the
    # remainder of a longer walk, or it was just about to issue a command.
    seen = set(path)
    todo = deque((q,0) for q in path)
    maximum = 0
    while todo:
        ((a,b,c),name,left),t = todo.popleft()
        maximum = max(maximum,t)
        prev = []
        right,reverse = (c,a,b),(b,c,a)
        if 0<=left<3:
            prev.append((right,name,left+1))
        if -3<left<=0:
            prev.append((reverse,name,left-1))
        for direction,x,ok in rules[name,left]:
            i,j,h = right if direction==1 else reverse
            if ok and i<d and h>0:
                prev.append(((i+1,j,h-1),x,0))
            if not ok and (not i or h==d):
                prev.append(((i,j,h),x,0))
        for z in prev:
            if z not in seen:
                seen.add(z)
                todo.append((z,t+1))
    return len(seen),maximum


def reduced():
    data = rows('motion')
    for name in ('base','turn'):
        turn = name=='turn'
        rules = ancestors(turn)
        for d in range(1,16,2):
            classes = Counter(sum(q) for q in product(range(d+1),repeat=3))
            for k in range(1,3*d):
                row = data.pop(0)
                path,net,wins = cycle(d,k,turn)
                size,depth = basin(d,path,rules)
                assert size==42*classes[k]
                assert list(row.values())==[name,*map(str,(d,k,size,depth,1,len(path),0,1,
                                                          wins+4,wins,4,net,net))]
    assert not data
    for r in rows('equality'):
        tags = r['tags']
        i = int(r['from'])
        assert tags[i]==tags[i-1]
        eq = len(set(tags))==1
        assert int(r['eligible'])==1+2*eq
        assert int(r['cases'])==int(r['unique_after'])==96
        assert int(r['intended_active'])==96*(not eq)
        assert int(r['other_active'])==96*eq
    print('Local selection and two inverse graph traversals: 2 x 434784 states.')


def blocks(word,d):
    # Build a whole round on bit strings using only the first ticket and last
    # hole; no site-by-site swaps or spatial movement routine are called.
    y = [word[j:j+d] for j in range(0,3*d,d)]
    k = word.count('1')
    q = tuple(p.count('1') for p in y)
    count = wins = fires = walk = reads = moves = 0
    for phase,i,ok in schedule(d,q):
        count += 1
        moves += len(routing(phase,ok,False)[1])
        a = y[i].find('1')
        b = y[i-1].rfind('0')
        assert ok==(a!=-1 and b!=-1)
        if a<0:
            walk += 2*d
            reads += d
            continue
        walk += 2*a
        reads += a+1
        fires += a
        if b<0:
            y[i] = '1'+'0'*a+y[i][a+1:]
            walk += 2*d
            reads += d
            continue
        wins += 1
        walk += 2*(d-1-b)
        reads += d-b
        fires += d-b
        y[i] = '0'*(a+1)+y[i][a+1:]
        y[i-1] = y[i-1][:b]+'1'*(d-b)
    z = 1 if 2*k>3*d else 2
    return [''.join(y[z:]+y[:z]),count,wins,fires,walk,reads,moves]


def audit():
    reduced()
    raw = rows('physical')
    totals = Counter()
    index = {(int(r['n']),int(r['K'])):r['first_after_two'] for r in rows('returns')}
    assert len(raw)==len({r['word'] for r in raw})==33282 and len(index)==24
    for row in raw:
        w = row['word']
        n,k = len(w),w.count('1')
        d = n//3
        dest,*cost = blocks(w,d)
        end = index[n,k]
        low = 2*k<n
        t = 0 if end==w else (1 if dest==end else 2)
        expected = [n,k,w,dest,*cost,(-1 if low else 1),(5 if low else 1),t]
        assert list(row.values())==list(map(str,expected))
        if t==2:
            assert blocks(dest,d)[0]==end
        if not t:
            q,count = fixed(d,k)
            assert dest==w and cost[1]==count and cost[2]==d*count
        totals[t] += 1
    assert totals=={0:24,1:33135,2:123}
    print('Microscopic maps checked by direct bit-string operations:',sum(totals.values()))


if __name__=='__main__':
    audit()
