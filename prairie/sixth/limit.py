"""Check all delay rows with the separate dense event engine. No fast-forward."""
from collections import Counter
from replay import File, NEAR, BLANK, move

A, B = 6*12+6, 6*12+7


def inputs(distance, turn, excursions, waits):
    # Explicit row and column paths, without relative movement commands.
    visitor = [(row,7) for row in range(6,1,-1)]
    visitor += [(1,7),(2,7)]*waits
    visitor += [(row,7) for row in range(3,2+turn)]
    visitor += [(row,8) for row in range(1+turn,7)]
    visitor += [(6,9),(6,8)]*excursions
    visitor += [(5,8),(5,7),(5,6),(6,6)]
    visitor += [(row,6) for row in range(5,-1,-1)]
    second = [12*r+c for r,c in visitor]
    first = [A-distance+t if t<distance else A-(t-distance)%2 for t in range(len(visitor))]
    for brush in (first,second):
        assert all(v in NEAR[u] and v!=B for u,v in zip(brush,brush[1:]))
    return list(zip(first,second,strict=True))


def run(data, d,h,e,b,m):
    pairs = inputs(d,e,b,m)
    feed = list(map(Counter,pairs))
    T = 13+2*m+2*b
    L = 4+2*m
    assert len(pairs)==T+7 and pairs[T]==(A,A) and pairs[L]==(77,31)
    histories = []
    def compute(start=0, skip=None, block=False):
        trail = [] if start==0 else histories[0][:start]
        state = trail[-1] if trail else BLANK
        for t in range(start,len(feed)):
            state = move(state, feed[t],h,True,quiet=(A,B) if block and t==T+1 else None,
                         omit=(A,B) if t==skip else None)
            trail.append(state)
        histories.append(trail)
        assert not any(s[1] for s in trail[:T]) and trail[T][1]=={A}
        return trail

    orig = compute()
    late = compute(T+1,block=True)
    dry = next((j for j in range(T+1) if not orig[j][0][B]),-1)
    contact = all(s[0][A] and s[0][B] for s in orig[20:T+1]) if m>=16 else -1
    sends = bool(orig[T][0][B])
    reaches = B in orig[T+1][1] and B not in late[T+1][1]
    other = [(j,v) for j in range(T+2,T+7) for v in range(144) if v not in (A,B)
             and (v in orig[j][1])!=(v in late[j][1])]
    first = min(other,default=(-1,-1))
    answers = [d,h,e,b,m,T,dry,int(contact),int(sends),int(reaches),int(bool(other)),*first]
    if m<16:
        data.take(*answers,*([-1]*15))
        return
    def equals(traj,t):
        # Same brush phase, all 144 depths and every current fire determine the next tick.
        if L<t+2:
            return -1
        even = pairs[t]==pairs[t+2] and pairs[t+1]==(78,19)
        return int(even and traj[t][:2]==traj[t+2][:2])
    assert equals(orig,20)==1
    all_sent = all((A,B) in orig[j][2] for j in range(20,L+1))
    answers += [equals(orig,20),int(all_sent),*(orig[k][0][B] for k in (20,21,T,T+1))]
    good = reaches and bool(other)
    for j in (20,21):
        broken = compute(j,skip=j)
        paid = (A,B) in orig[j][2]
        assert sum(orig[j][0])==sum(broken[j][0])
        assert broken[j][0][A]-orig[j][0][A]==int(paid)
        dry_end = not broken[T][0][B]
        same = [s[1] for s in broken]==[s[1] for s in late]
        cycle = equals(broken,36)
        assert cycle==(-1 if m==16 else 1)
        good &= paid and dry_end and same
        answers += [int(paid),int(dry_end),int(same),cycle]
        if (d,h)==(3,12):
            assert all_sent and contact and paid and dry_end and reaches and other
            assert orig[20][0][B]==orig[21][0][B]==2
            assert all(not s[0][B] for s in broken[j+1:])
            assert broken[36][:2]==broken[L][:2]
            # Post-hoc diagnostic, not the registered success criterion.
            split = next(t-T for t in range(T,T+7) if late[t][1]!=broken[t][1])
            diag[split,B in late[T+3][1],first[0]-T,first[1]]+=1
    data.take(*answers,int(good))
    assert not good
    # Compare entire departure states, all downstream depths and fires to m=16.
    signature = [[s[:2] for s in sim[L:]] for sim in histories]
    key = d,h,e,b
    if m==16:
        suffix[key] = signature
    else:
        assert suffix[key]==signature


if __name__=='__main__':
    suffix,diag = {},Counter()
    data = File('loop')
    for d in [1,3,5]:
        for h in range(6,13):
            for e in range(1,5):
                for b in range(4):
                    for m in list(range(18))+[128,1024]:
                        run(data,d,h,e,b,m)
    data.done()
    assert len(suffix)==336 and sum(diag.values())==128
    print('Delay-independent suffixes:',len(suffix))
    print('d3 H12: early vs late split, Y hot at +3 after late cut, first outside lag, cell, count')
    for k,v in sorted(diag.items()):
        print(*k,v)
