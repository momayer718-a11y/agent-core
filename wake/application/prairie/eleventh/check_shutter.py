"""Seat-by-seat audit of the outlet intervention, including first-product loss."""
from collections import Counter
from independent import read, require, initial


def audit(n,k,d,h,r,T,board,J,discard):
    seats = list(initial(n,k,0)[0])
    seen, stream = {}, []
    release = [0, 0]
    end = 0
    for t in range(200_000):
        # J is an exterior setting. At T==J the first exceptional motion is
        # still pending until the next step, so record repeats only after J.
        phase = (tuple(sorted(seats)), max(0,release[0]-t), max(0,release[1]-t),
                 max(0,end-t))
        if t >= T and t > J:
            if phase in seen:
                return stream, seen[phase]
            seen[phase] = t
        before = set(seats)
        gate = hit = sale = waste = refill = 0
        for u, pos in enumerate(seats):
            if pos == n:
                seats[u] = 1
                continue
            dest = (pos+1)%n
            if dest in before:
                continue
            if pos == 0:
                if t and t < T:
                    continue
                dest = n if t == 0 and board == 2 else 1
                gate = 1
            if pos == 1:
                if t < J:
                    continue
                if t == J and discard:
                    waste = 1
                else:
                    sale = 1
            if pos == d-1:
                hit = 1 if t < end else 2
                release[hit-1] = t+h+1
            if pos == n-1:
                refill = 1
            seats[u] = dest
        if refill:
            end = t+r+1
        require(len(set(seats)) == k, seats)
        stream.append((phase, gate, hit, sale, waste))
    raise RuntimeError('unresolved')


def check_fifth():
    source = read('shutter')
    totals, cuts = Counter(), Counter()
    for row in read('idle_a','idle_b','idle_c'):
        n = row['n']
        for k,d,h,r,T,word,_ in row['tests']:
            *args,records = next(source)
            require(args == [n,k,d,h,r,T,word] and len(records)==2,args)
            delayed = []
            for board, sequence in enumerate(records,1):
                require(len(sequence)==T-board+1, args)
                marks = []
                last = None
                for J,item in enumerate(sequence,board):
                    real, lag = audit(n,k,d,h,r,T,board,J,False)
                    sham, lag2 = audit(n,k,d,h,r,T,board,J,True)
                    require(lag==lag2 and len(real)==len(sham), args)
                    for j,(a,b) in enumerate(zip(real,sham)):
                        require(a[:3]==b[:3] and
                                (a==b if j!=J else a[3:]==(1,0) and b[3:]==(0,1)), args)
                    loop = real[lag:]
                    normal = min(tuple(loop[i:]+loop[:i]) for i in range(len(loop)))
                    if J==T:
                        require(last==normal, (args,board,J))
                    last = normal
                    # The first two effective departure phases differ by s.
                    s = max(2, T-J+1)
                    expected = 'A' if d-r <= s <= d-1 else 'B'
                    if max(s,n-s) > h:
                        expected = expected.lower()
                    ticks = [i for i,x in enumerate(loop) if x[2]]
                    sides = [loop[i][2] for i in ticks]
                    support = [sum(x[0][j]>0 for x in loop) for j in (1,2)]
                    require(sides and all(j=='AB'.index(expected.upper())+1 for j in sides),
                            (args,J,sides))
                    require((max(support)==len(loop)) == expected.isupper(), args)
                    got = [J,[sum(x[3] for x in z[:T]) for z in (real,sham)],lag,
                           len(loop),sum(x[3] for x in loop),
                           [i for i,x in enumerate(real[:lag]) if x[1]],ticks,sides,
                           support,expected]
                    require(item==got and got[1]==[int(J<T),0],(args,board,got,item))
                    marks.append(expected)
                    totals['pairs']+=1
                    totals['early']+=J<T
                require(word[board-1]==marks[0] and marks[-1]==word[2],args)
                delayed.append(marks[-1])
                totals['same']+=marks[0]==marks[-1]
                if len(marks)>2:
                    totals['one_eligible']+=1
                    totals['one_diff']+=marks[0]!=marks[1]
                    totals['one_flip']+=marks[0]!=marks[1] and marks[1].isupper()
                    if word[:2]=='AB':
                        totals['lost_match']+=marks[0]!=marks[1]
            cuts[word[:2],''.join(delayed)]+=1
    require(next(source,None) is None,'trailing shutter rows')
    require(totals==Counter(pairs=10458,early=9154,same=372,one_eligible=1265,
                            one_diff=750,one_flip=701,lost_match=375),totals)
    for key in ('AB','BA'):
        require(cuts[key,'BB']==186 and cuts[key,'bb']==140,cuts)
    print('shutter',dict(totals),flush=True)


if __name__ == '__main__':
    check_fifth()
