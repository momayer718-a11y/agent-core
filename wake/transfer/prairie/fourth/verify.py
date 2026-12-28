"""Read-only check by joining two half-walks at their midpoint."""
import csv
import signal
from collections import Counter
from itertools import combinations


def read(name):
    with open(name+'.csv') as f:
        return list(csv.reader(f))


def grid(h,w):
    result = {}
    for i in range(h*w):
        y,x = divmod(i,w)
        result[i] = [r*w+c if 0<=r<h and 0<=c<w else i
                     for r,c in [(y-1,x),(y+1,x),(y,x-1),(y,x+1)]]
    return result,sorted((i,j) for i,row in result.items() for j in row if i<j)


def walks(board,cuts,start,hole,n):
    rows = [row.copy() for row in board.values()]
    if hole is not None:
        rows[hole][rows[hole].index(hole)] = -1
    for i,j in cuts:
        rows[i][rows[i].index(j)] = i
        rows[j][rows[j].index(i)] = j
    v = [0]*(len(rows)+1)
    v[start] = 1
    key = []
    # The substochastic transition matrix scaled by four is symmetric.
    # At -1 a permanent zero implements loss. No outgoing path returns.
    for _ in range(n//2):
        u = [v[a]+v[b]+v[c]+v[d] for a,b,c,d in rows]+[0]
        key.extend((sum(a*b for a,b in zip(v,u)),sum(x*x for x in u)))
        v = u
    return tuple(key)


def check_first():
    data = read('first')[1:]
    assert len(data)==126
    for h,w,total in [(1,43,42),(7,7,84)]:
        board,edges = grid(h,w)
        healthy = walks(board,[],0,None,32)
        obs = {e:walks(board,[e],0,None,32) for e in edges}
        rows = [r for r in data if int(r[0])==h]
        assert len(rows)==len(edges)==total
        assert sorted((int(r[2]),int(r[3])) for r in rows)==edges
        times,sizes,pure = [],[],[]
        for r in rows:
            e = int(r[2]),int(r[3])
            key = obs[e]
            group = [k for k in edges if obs[k]==key]
            images = {e}
            if h==w:
                images.add(tuple((i%w)*w+i//w for i in e))
            t = next((i+1 for i in range(32) if key[i]!=healthy[i]),0)
            exact = int(set(group)<=images)
            assert r==list(map(str,[h,w,*e,t,'%d-%d'%min(group),len(group),exact,
                                     ' '.join(map(str,key))]))
            times.append(t)
            sizes.append(len(group))
            pure.append(exact)
        result = (sum(x==1 for x in Counter(times).values()),sizes.count(1),
                  sum(pure),max(Counter(times).values()),max(sizes))
        assert result==((16,16,16,26,26) if h==1 else (0,0,84,12,2))
        print(h,w,result,flush=True)


def check_second():
    board,edges = grid(6,6)
    pairs = list(combinations(edges,2))
    rim = [i for i,row in board.items() if i in row]
    devices = [('base0',0,None)]+[('leak'+str(i),0,i) for i in rim]
    devices += [('move'+str(i),i,None) for i in rim]
    header,*data = read('pairs')
    summary = read('devices')[1:]
    assert header==['id','u','v','x','y']+[d[0] for d in devices]
    assert len(summary)==len(devices)==41 and len(data)==len(pairs)==1770
    for i,(e,f) in enumerate(pairs):
        assert len(data[i])==46 and list(map(int,data[i][:5]))==[i,*e,*f]
    for k,(name,port,hole) in enumerate(devices):
        seen = {}
        ids = [seen.setdefault(walks(board,p,port,hole,40),i) for i,p in enumerate(pairs)]
        assert ids==[int(r[k+5]) for r in data],name
        sizes = list(Counter(ids).values())
        result = [sizes.count(1),len(sizes),max(sizes)]
        assert summary[k]==[name,*map(str,result)]
        ambiguous = hole in (0,35) if hole is not None else port in (0,5,30,35)
        assert result==([30,900,2] if ambiguous else [1770,1770,1])
    print('Verified 126 single cuts and 72570 device/pair cases')


if __name__=='__main__':
    if not __debug__:
        raise SystemExit('Assertions must be enabled')
    signal.alarm(300)
    check_first()
    signal.alarm(300)
    check_second()
