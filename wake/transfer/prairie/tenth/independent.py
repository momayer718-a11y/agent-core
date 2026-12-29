"""Separate calculation via boundary encounters, then graph peeling."""
from array import array
from collections import Counter, deque

SIZE = 65536
WEST = 19


def board_graph():
    # Internal connections between cell faces, with unconnected faces left on the rim.
    link = [-1]*64
    for row in range(4):
        for col in range(4):
            home = 16*row+4*col
            if col<3:
                link[home+1],link[home+7] = home+7,home+1
            if row<3:
                link[home+2],link[home+16] = home+16,home+2
    rim = [side for side in range(64) if link[side]<0]
    assert len(rim)==16
    # Explicit pairs. Address (side + 64*orientation) determines the exit.
    pair = [-1]*128
    for level in range(0,64,4):
        for u,v in ((0,1),(2,3),(64,67),(65,66)):
            pair[level+u],pair[level+v] = level+v,level+u
    assert all(pair[pair[i]]==i for i in range(128))
    return link,rim,pair


class Flights:
    def __init__(self):
        link,rim,pair = board_graph()
        self.rim = rim
        self.slot = {k:i for i,k in enumerate(rim)}
        self.end = array('I',[0])*(SIZE*16)
        self.delay = array('I',[0])*(SIZE*16)
        self.used = array('H',[0])*(SIZE*16)
        seen = bytearray(SIZE*16)
        self.frozen = []
        for board in range(SIZE):
            for k,entry in enumerate(rim):
                side,z,n,mask = entry,board,0,0
                while True:
                    bit = 1<<(side//4)
                    mask |= bit
                    exit_at = pair[side+(64 if z & bit else 0)]%64
                    z += -bit if z & bit else bit
                    side = link[exit_at]
                    n += 1
                    if side<0:
                        break
                    if n>=64*SIZE:
                        raise AssertionError('boundary flight cap')
                dest = z*16+self.slot[exit_at]
                assert not seen[dest]
                seen[dest] = 1
                idx = 16*board+k
                self.end[idx],self.delay[idx],self.used[idx] = dest,n,mask
            side = WEST
            for t in range(1,65):
                face = pair[side+(64 if (board>>(side//4))%2 else 0)]%64
                if face==WEST:
                    self.frozen.append(t)
                    break
                side = face if link[face]<0 else link[face]
            else:
                raise AssertionError('static cap')
        assert all(seen)

    def returns(self,entry,other=None):
        """Stop only at an open rim side. Every other rim visit costs no extra step."""
        source = self.slot[entry]
        stop = {self.slot[WEST]}
        if other is not None:
            stop.add(self.slot[other])
        assert source in stop
        values,visits = [],array('H')
        for idx in range(source,SIZE*16,16):
            total,mask = 0,0
            while True:
                total += self.delay[idx]
                mask |= self.used[idx]
                idx = self.end[idx]
                if idx%16 in stop:
                    break
                if total>=64*SIZE:
                    raise AssertionError('return cap')
            values.append((total,idx//16,self.rim[idx%16]))
            visits.append(mask)
        return values,visits


def single(flights,table):
    response,_ = flights.returns(WEST)
    assert len(table)==SIZE+1
    for i,(c,j,x) in enumerate(response):
        u,k,y = response[j]
        assert x==y==WEST
        assert table[i+1]==(i,j,k,c,u,c,c,u,flights.frozen[i])
        assert response[65535-k]==(u,65535-j,WEST)
    assert sorted(r[1] for r in response)==list(range(SIZE))


def peeled(line):
    # Prune vertices of zero indegree. The residual graph consists solely of cycles.
    degrees = [0]*SIZE
    for latency,node,door in line:
        degrees[node] += 1
    queue = deque(k for k,d in enumerate(degrees) if d==0)
    removed = []
    while queue:
        k = queue.popleft()
        removed.append(k)
        other = line[k][1]
        degrees[other] -= 1
        if not degrees[other]:
            queue.append(other)
    table = [None]*SIZE
    for k,d in enumerate(degrees):
        if not d or table[k] is not None:
            continue
        assert d==1
        ring = [k]
        while line[ring[-1]][1]!=k:
            ring.append(line[ring[-1]][1])
        assert min(ring)==k
        costs = [line[r][0] for r in ring]
        suffix = (len(ring),sum(costs),sum(x<=32 for x in costs),max(costs))
        for phase,c in enumerate(ring):
            table[c] = (k,phase,0,*suffix)
    for k in reversed(removed):
        latency,node,_ = line[k]
        a,h,t,l,s,z,m = table[node]
        table[k] = (a,(h-1)%l,t+1,l,s,z,max(latency,m))
    return table


def compare_counts(arms,rows):
    """Rebuild one-shot counts by sorting the two deadline bits into bins."""
    for row in rows:
        b,x,y,mode,*stats = row
        selected = [(i,arms[y][i][0],arms[y][j][0]) for i,(t,j,_) in enumerate(arms[x])
                    if mode=='all' or t<=32]
        bins = Counter((a>32,c>32) for i,a,c in selected)
        cold,hot = (sum(item[col] for item in selected) for col in (1,2))
        first_gain = next((i for i,a,c in selected if a>32>=c),-1)
        first_loss = next((i for i,a,c in selected if c>32>=a),-1)
        check = [len(selected),sum(c<a for _,a,c in selected),sum(c==a for _,a,c in selected),
                 sum(c>a for _,a,c in selected),cold,hot,cold-hot,bins[False,False],
                 bins[True,False],bins[False,True],bins[True,True],first_gain,first_loss]
        assert check==stats


def validate_long(b,x,arms,passed,visit,detail,row):
    source,target = arms[WEST],arms[x]
    t = peeled(target)
    assert all(a==b0 for a,b0 in zip(t,passed,strict=True))
    region = sum(1<<k for k in range(16)
                 if abs(k%4-b//4%4)+abs(k//4-b//16)<=1)
    totals = [0]*15
    for i,(duration,k,exit_at) in enumerate(source):
        a,r,c,n,f,g,z = t[i]
        aa,rr,cc,nn,ff,gg,zz = t[k]
        totals[2 if a!=aa else 1 if r!=rr else 0] += 1
        m = f*nn-ff*n
        d = gg*n-g*nn
        totals[3+(0 if m>0 else 2 if m<0 else 1)] += 1
        totals[6+(0 if d>0 else 2 if d<0 else 1)] += 1
        assert tuple(detail[i+1][:10])==(i,k,a,r,c,z,aa,rr,cc,zz)
        if duration>32:
            continue
        cold_late,hot_late = target[i][0]>32,target[k][0]>32
        if cold_late!=hot_late:
            pos = int(hot_late)
            totals[9+pos] += 1
            persistent = (z<=32 and gg<nn) if pos else (zz<=32 and g<n)
            if persistent:
                totals[11+pos] += 1
                if not (visit[i]&region):
                    totals[13+pos] += 1
    assert list(row[2:17])==totals
    assert max(z[2]+z[3] for z in t)<=SIZE
