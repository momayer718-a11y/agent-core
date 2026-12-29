"""Long-term movement, finite plate life and a single diagnostic re-spacing."""
from itertools import combinations
import json
import ring


def ones(x):
    while x:
        lo = x & -x
        yield lo.bit_length()-1
        x -= lo


def detach(word,start,period):
    # Return the contact ticks of the H-th slip, indexed from zero at the ring.
    first = (1<<start)-1
    earlier = word & first
    later = word >> start
    total = earlier.bit_count()
    m = later.bit_count()
    head = []
    for t in ones(earlier):
        head.append(t)
        if len(head)>=max(ring.WALL):
            break
    loop = []
    if total<max(ring.WALL):
        for u in ones(later):
            loop.append(u)
            if len(loop)>=max(ring.WALL):
                break
    for h in ring.WALL:
        if total>=h:
            yield head[h-1]
        elif m:
            repeats,k = divmod(h-total-1,m)
            yield start+repeats*period+loop[k]
        else:
            yield None


def remote(m):
    n = len(m.words)
    left = [[(1<<n)-1]*n for _ in ring.WALL]
    last = [-1]*len(ring.WALL)
    for i,j in combinations(range(n),2):
        word = m.words[i]^m.words[j]
        if not word:
            continue
        for a,t in enumerate(detach(word,m.start,m.period)):
            if t is not None:
                left[a][n-1-j] ^= 1<<i
                left[a][n-1-i] ^= 1<<j
                last[a] = max(last[a],t+ring.TRANSIT)
    rates = ring.counts(m)
    return [ring.judge(row,rates)+[t] for row,t in zip(left,last)]


def restored(m,p):
    t = len(m.words)*p
    words = []
    for x in m.words:
        # Keep every dispatch strictly before t. At t the new pattern begins.
        z = x & ((1<<min(m.start,t))-1)
        cycle = x >> m.start
        for j in range(m.start,t,m.period):
            z |= cycle << j
        words.append((z & ((1<<t)-1)) | (1<<t))
    return ring.Run(t,p,0,0,tuple(words))


def spacings(m,p):
    # On a repeated state, every cart crosses one station per p moves on
    # average. Saturating the maximum implies no waits anywhere on that cycle.
    n = len(m.words)
    counts = ring.counts(m)
    if sum(counts)*p!=m.period*n or min(counts)!=max(counts):
        raise ArithmeticError('period contains a wait')
    passages = list(ones(m.words[0]>>m.start))
    lengths = [b-a for a,b in zip(passages,passages[1:]+[passages[0]+m.period])]
    return min(lengths),max(lengths),counts[0]


def record(n,p,q,d):
    m,work = ring.crossing(n,p,q,d)
    if m is None:
        return None
    if work!=[1,d,1]:
        raise ArithmeticError('load')
    current = remote(m)
    lo,hi,rate = spacings(m,p)
    locked = ring.judge([(1<<n)-1]*n,ring.counts(m))
    if locked!=[0,-1,n*n,rate,rate,n*rate,0]:
        raise ArithmeticError('locked')
    return [m.start,m.period,m.hits,m.queue,lo,hi,rate,current]


def survey():
    for n in range(2,33):
        for p in range(2,9):
            # No shared reservation: parallel motion persists. A common
            # halt translates all clocks equally. Verify one full interval
            # at every starting phase, without depending on a lane label.
            for q in range(p):
                for mode in ('halt','separate'):
                    z = ring.traffic(n,p,q,2*p,mode)
                    if len(set(z.words))!=1 or z.period!=p or min(ring.counts(z))!=1:
                        raise ArithmeticError('baseline')
            erased = remote(restored(ring.traffic(n,p,0,1),p))
            # p=2 only repeats the one-stroke subgroup of the previous study.
            inputs = [(0,1)] if p==2 else [(q,d) for q in range(p)
                                           for d in range(1,2*p+1)]
            catalog,idx = [],[]
            for q,d in inputs:
                rec = record(n,p,q,d)
                if rec not in catalog:
                    catalog.append(rec)
                idx.append(catalog.index(rec))
            yield dict(n=n,p=p,reset=erased,profiles=catalog,index=idx)


if __name__=='__main__':
    for row in survey():
        print(json.dumps(row,separators=(',',':')),flush=True)
