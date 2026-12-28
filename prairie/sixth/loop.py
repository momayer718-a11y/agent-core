"""Two walkers, no externally timed fire. Simulate each delay in full."""
from collections import Counter
from pulse import deposit, fire
from wet import emit, table, neighbours

X, Y = 78, 79
N = neighbours(12)
HEADER = ('d cap e b m T first_dry_y contact20 send hits third outside_tick outside_cell '
          'period20 every_drop q20 q21 qT qT1 '
          'gave20 dry20 match20 period36a gave21 dry21 match21 period36b both')


def routes(d, e, b, m):
    # The horizontal step replaces exactly one of the five available steps.
    dirs = [-12]*4 + [-12,12]*m + [1 if j == e else 12 for j in range(1,6)]
    dirs += [1,-1]*b + [-12,-1,-1,12] + [-12]*6
    pos = [(X-d,Y)]
    for t,dy in enumerate(dirs,1):
        a,c = pos[-1]
        pos.append((a + (1 if t<=d or t%2 else -1), c+dy))
        assert pos[-1][0] in N[a] and pos[-1][1] in N[c]
        assert Y not in pos[-1]
    assert len(pos) == 20+2*(b+m)
    assert [t for t,(u,v) in enumerate(pos) if u==v] == [len(pos)-7]
    return pos


def step(last, pair, cap, block=False, leak=False):
    q,hot = deposit(last,Counter(pair),cap,(X,Y) if block else None)
    transfers = {(i,j) for i,h in q.items() if h>=5 and i not in hot
                 for j in N[i] if j in q and q[j]<=h-4 and j not in hot}
    if leak:
        transfers.discard((X,Y))
    for i,j in transfers:
        q[i] -= 1
        q[j] += 1
    return (q,hot), (X,Y) in transfers


def check(d,cap,e,b,m):
    path = routes(d,e,b,m)
    T = len(path)-7
    depart = 4+2*m
    hist,paid = [],[]
    world = {},set()
    for u,pair in enumerate(path):
        world,given = step(world,pair,cap)
        hist.append(world)
        paid.append(given)
        assert u>=T or not world[1]
    dry = next((i for i in range(T+1) if Y not in hist[i][0]),-1)
    assert dry<0 or all(Y not in h for h,_ in hist[dry:])
    send = (X,Y) in fire(hist[T])
    tail = hist[:T+1]
    for t in range(T+1,T+7):
        tail.append(step(tail[-1],path[t],cap,block=t==T+1)[0])
    hits = Y in hist[T+1][1] and Y not in tail[T+1][1]
    effect = next(((t,j) for t in range(T+2,T+7) for j in sorted(
        (hist[t][1]^tail[t][1])-{X,Y})), (-1,-1))
    assert effect[0]==-1 or hits
    row = [d,cap,e,b,m,T,dry,int(dry==-1) if m>=16 else -1,
           int(send),int(hits),int(effect[0]>=0),*effect]
    if m<16:
        return row+[-1]*(len(HEADER.split())-len(row))
    def periodic(s,k):
        if depart<k+2:
            return -1
        return int(path[k]==path[k+2] and s[k]==s[k+2])
    row.extend((periodic(hist,20),int(all(paid[20:depart+1])),
                *(hist[t][0].get(Y,0) for t in (20,21,T,T+1))))
    success = bool(hits and effect[0]>=0)
    for j in (20,21):
        alt = hist[:j]
        for t in range(j,T+7):
            alt.append(step(alt[-1],path[t],cap,leak=t==j)[0])
        assert sum(alt[j][0].values())==sum(hist[j][0].values())
        assert hist[j][0].get(Y,0)-alt[j][0].get(Y,0)==int(paid[j])
        gone = Y not in alt[T][0]
        same = all(a[1]==c[1] for a,c in zip(alt,tail,strict=True))
        row.extend((int(paid[j]),int(gone),int(same),periodic(alt,36)))
        success &= paid[j] and gone and same
    return row+[int(success)]


def run():
    rows = [check(d,h,e,b,m) for d in (1,3,5) for h in range(6,13)
            for e in range(1,5) for b in range(4) for m in (*range(18),128,1024)]
    assert len(rows)==6720 and all(len(r)==len(HEADER.split()) for r in rows)
    emit('loop.csv', table(HEADER,rows))


if __name__ == '__main__':
    run()
