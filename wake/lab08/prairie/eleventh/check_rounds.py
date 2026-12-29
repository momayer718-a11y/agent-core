"""Joint repeat detection, with fresh intervention tests by suffix membership."""
from collections import Counter
from itertools import groupby

from independent import (LAST,STAMP,ACCESS,read,move,without,put,available,union)
from check_words import unpack,initial,is_case,clear


def compare(L,b,word):
    cache = {}

    def travel(x):
        if x in cache:
            return cache[x]
        cars = x
        marks = []
        for j in word:
            cars,e = move(cars,j)
            marks.append(e)
        graph = union(marks[-L:])
        ride = available(cars,graph)
        kicked = available(cars,graph & ~LAST)
        after = move(cars,1)[0] if ride else cars
        cache[x] = after,ride,kicked,tuple(marks)
        return cache[x]

    x,y = initial(b)[:2]
    path,where,x_seen,y_seen = [],{},{},{}
    ax = ay = None
    miss = slip = other = redundant = 0
    while (x,y) not in where:
        i = len(path)
        where[x,y] = i
        if ax is None and x in x_seen:
            ax = (x_seen[x],i-x_seen[x])
        if ay is None and y in y_seen:
            ay = (y_seen[y],i-y_seen[y])
        x_seen[x] = y_seen[y] = i
        a = travel(x)
        c = travel(y)
        if not a[1] and not miss:
            miss = i+1
        if not slip and (not a[1] or not is_case(x,word,L)):
            slip = i+1
        if c[1] and not other:
            other = i+1
        redundant |= a[2]
        path.append((x,y,a,c))
        x,y = a[0],c[0]
    if ax is None:
        ax = x_seen[x],len(path)-x_seen[x]
    if ay is None:
        ay = y_seen[y],len(path)-y_seen[y]
    rx,px = ax
    ry,py = ay
    ar = sum(z[2][1] for z in path[rx:rx+px])
    cr = sum(z[3][1] for z in path[ry:ry+py])
    steady = where[x,y]
    assert not slip or slip>=2
    assert miss!=1 and other!=1
    qualifies = int(not slip and not other)
    trace = (STAMP[2],LAST)
    line = trace+path[0][2][-1]
    opposite = trace+path[0][3][-1]
    first_loss = first_gain = lack = extra = 0
    intact = 1
    for j in range(2,len(line)):
        first_loss += bool(opposite[j] and not line[j])
        first_gain += bool(line[j] and not opposite[j])
        current = ACCESS[union(line[max(0,j-L+1):j+1])]
        alt = ACCESS[union(opposite[max(0,j-L+1):j+1])]
        intact &= current & 1
        lack += (alt & ~current & ~1).bit_count()
        extra += (current & ~alt & ~1).bit_count()
    original = (1,intact,int(first_loss>0),int(first_gain>0),int(first_loss>first_gain),
                first_loss,first_gain,lack,extra)
    loss = gain = reboot = regains = 0
    if qualifies:
        for z in path[steady:]:
            for a,c in zip(z[2][-1],z[3][-1]):
                loss += bool(c and not a)
                gain += bool(a and not c)
        if intact:
            seq = trace
            for z in path+[path[steady]]:
                seq += z[2][-1]
            intact = int(all(ACCESS[union(seq[max(0,j-L+1):j+1])] & 1
                             for j in range(2,len(seq))))
        loop = {z[0] for z in path[steady:]}
        for a in loop:
            cut = put(without(a,1),0)
            visited = set()
            while cut not in visited:
                visited.add(cut)
                cut = travel(cut)[0]
            reboot += any(travel(v)[1] for v in visited)
            regains += bool(visited & loop)
    else:
        intact = 0
    return ((miss,slip,other), (rx,px,ar,ry,py,cr),
            (px,py,loss,gain,reboot,regains) if qualifies else None,original,
            (1,int(not miss),int(not slip),int(not other),qualifies,intact,
             int(not miss and redundant),int(ar*py>cr*px),int(ar*py==cr*px),
             int(ar*py<cr*px),int(loss>0),int(loss>gain),int(reboot>0),int(regains>0)))


def audit():
    expected = {'departures':Counter(),'orbits':Counter(),'prices':Counter()}
    winners = iter(unpack('recurring'))
    full = {tuple(map(int,list(z.values())[:3])):tuple(map(int,list(z.values())[3:]))
            for z in read('rounds')}
    cost = {tuple(map(int,list(z.values())[:3])):tuple(map(int,list(z.values())[12:]))
            for z in read('later') if int(z['specific'])}
    passed = checked = 0
    for key,block in groupby(unpack('cohort'),key=lambda item:item[:3]):
        stats = [0]*14
        bills = [0]*9
        for k,L,H,b,word in block:
            when,orbit,ledger,raw,fields = compare(L,b,word)
            checked += 1
            for j,v in enumerate(fields):
                stats[j] += v
            for j,v in enumerate(raw):
                bills[j] += v
            expected['departures'][key+when] += 1
            expected['orbits'][key+orbit] += 1
            if ledger:
                passed += 1
                assert next(winners)==(k,L,H,b,word)
                expected['prices'][key+ledger] += 1
        assert tuple(stats)==full[key], (key,stats,full[key])
        assert tuple(bills)==cost[key], (key,bills,cost[key])
    assert next(winners,None) is None
    for name,target in expected.items():
        assert target=={tuple(map(int,list(z.values())[:-1])):int(z['cases']) for z in read(name)}
    clear()
    return checked,passed


if __name__=='__main__':
    print(audit())
