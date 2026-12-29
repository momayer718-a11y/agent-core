"""Check transport aliases by geometry, then independently replay fall counts."""
from itertools import permutations
from math import prod
from check_early import H,require,rows,schedules


def arrangements(length):
    a,b = 1,1
    for _ in range(length):
        a,b = b,a+b
    return a


def long_check():
    data = rows('backlog')
    forced_cases = forced_total = count = 0
    waste = [0]*len(H)
    for n in range(3,37):
        for p in range(3,9):
            z = next(data)
            require([n,p]==[z['n'],z['p']],'long crossing')
            for d,row in zip(range(1,(n-1)*(p-2)+2),z['records'],strict=True):
                start,period,slips,drops = schedules(n,p,0,d)
                last = (d-1)//(p-2)
                pieces = 1+last//p
                span = n-pieces+1
                cut = (1<<n)-(1<<(span-1))
                forced = (1<<n)-(1<<span)
                expected = [start,period,sum(slips[1:]),cut,arrangements(span),forced]
                require(row[:6]==expected,'free stretches')
                count += 1
                forced_cases += int(forced!=0)
                forced_total += pieces-1
                # In the eventual period only the next source can have
                # identical phase. Earlier mismatches can release its plate.
                losses = []
                for i,x in enumerate(drops):
                    shifted = {0}|{t+p for t in x if t+p<start+period}
                    losses.append(len(shifted^drops[(i+1)%n]))
                require(cut==sum(1<<i for i,c in enumerate(losses) if c),'waiting segments')
                for k,(h,score) in enumerate(zip(H,z['catalog'][row[-1]],strict=True)):
                    empty = sum(c>=h for c in losses)
                    require(score==[0,n-empty,empty,0,int(not empty)],'downstream phase')
                    waste[k] += empty
    require(next(data,None) is None,'extra condition')
    return count,forced_cases,forced_total,waste


def pair_table(order):
    # Each real source has two visits in a lap. An anomaly at slot v
    # contributes one missing fall at 3v and one extra fall at 3v+1.
    n = len(order)
    arrivals = [(i+k,n+order.index(i)+k) for i in range(n) for k in range(3)]
    result = []
    for a,b in arrivals:
        key = {a%(2*n),b%(2*n)}
        exact = periodic = 0
        direct = [0]*len(H)
        staged = [0]*len(H)
        for r,(x,y) in enumerate(arrivals):
            if {x%(2*n),y%(2*n)}!=key:
                continue
            bit = 1<<(r//3)
            periodic |= bit
            # A full-lap wrap skips one missing-and-late pair at the start.
            cost = len({a,b}^{x,y})
            if not cost:
                exact |= bit
            for j,h in enumerate(H):
                if cost<h:
                    if r%3==0:
                        direct[j] |= bit
                    staged[j] |= bit
        result.append([exact,periodic]+direct+staged)
    return result


def fold_check():
    data = rows('fold')
    all_good = [0]*10
    local = [0]*10
    designs = tests = 0
    for n in range(2,37):
        z = next(data)
        require(n==z['n'],'fold size')
        straight = tuple(range(n))
        possible = permutations(straight) if n<8 else [straight,straight[::-1]]
        for order,(indexes,vector) in zip(possible,z['layouts'],strict=True):
            designs += 1
            tests += 3*n
            expected = pair_table(order)
            require(expected==[z['catalog'][j] for j in indexes],'two visits')
            for k in range(10):
                choices = [sum(row[k+2]==1<<i for row in expected[3*i:3*i+3])
                           for i in range(n)]
                require(prod(choices)==vector[k],'transport combinations')
                all_good[k] += all(t==3 for t in choices)
                local[k] += sum(choices)
                if n>2 and k>=5 and order==straight[::-1]:
                    require(all(t==3 for t in choices),'return trip')
    require(next(data,None) is None,'extra layout')
    return designs,tests,all_good,local


def rate(t,i,reverse,mode):
    if t<0 or mode in ('closed','idle','over') or (mode=='reset' and t>=36):
        return 2*int(t%3==0)
    if mode=='halt':
        return 2*int(t%3==1)
    slot,phase = divmod(t,3)
    delayed = slot%12 in (i,11-i if reverse else i+6)
    return (2-int(delayed),int(delayed),0)[phase]


def replay(reverse,taps,mode):
    # Source i uses outlet 5-i. Recompute wear directly on event arrays
    # indexed by source, independent of the hardware update code.
    A = [[[rate(t-5-3*k,i,reverse,mode) for t in range(83)] for k in range(taps)]
         for i in range(6)]
    B = [[rate(t-8,i,reverse,mode) for t in range(83)] for i in range(6)]
    stop = {}
    for i,b in enumerate(B):
        for j,paths in enumerate(A):
            release = []
            for line in paths:
                charge = 0
                for t,(x,y) in enumerate(zip(b,line)):
                    charge += abs(x-y)
                    if charge>=4:
                        release.append(t)
                        break
                else:
                    release.append(83)
            stop[i,j] = max(release) if mode!='locked' else 83
    trace = [[-1,[63]*6]]
    outcome = [[0]*3 for _ in range(3)]
    for t in range(83):
        masks = []
        for i in reversed(range(6)):
            left = [j for j in range(6) if t<stop[i,j]]
            masks.append(sum(1<<j for j in left))
            if left:
                pick = max(left) if mode=='reverse' else min(left)
                kind = int(pick!=i)
            else:
                kind = 2
            outcome[int(t>=5)+int(t>=47)][kind] += B[i][t]
        if masks!=trace[-1][1]:
            trace.append([t,masks])
    return trace,outcome


def shop_check():
    data = rows('shop')
    total = 0
    for folded in (False,True):
        for points in (1,3):
            for mode in ('closed','idle','over','work','discard','halt','locked','reverse','reset'):
                z = next(data)
                require((folded,points,mode)==(z['folded'],z['points'],z['mode']),'mode')
                actual = mode not in ('closed','idle')
                hit = 12 if mode=='halt' else int(actual and mode!='over')
                require(z['load']==[int(actual),int(actual and mode!='discard'),hit],'transverse')
                require(replay(folded,points,mode)==(z['changes'],z['scores']),'routing')
                total += 1
    require(next(data,None) is None,'extra trace')
    return total
