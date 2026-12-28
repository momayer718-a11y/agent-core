from pathlib import Path
from random import Random
from functools import lru_cache
from itertools import product


@lru_cache(None)
def geometry(n):
    full = (1 << (n*n)) - 1
    left = full // ((1 << n) - 1)
    return full, left, full ^ left


def start(n, density, seed):
    k = round(n*n//2 * (density/100))
    cells = Random(seed).sample(range(n*n), 2*k)
    return tuple(sum(1 << i for i in group) for group in (cells[:k], cells[k:]))


def run(n, state, block, duration, horizon):
    full, left, rest = geometry(n)
    wrap = n*n-n
    e, s = state
    moves = 0
    for t in range(duration+horizon):
        gate = block if t < duration else 0
        a = ((e << 1 & rest) | (e >> (n-1) & left)) & ~(e | s | gate)
        e ^= a | ((a & rest) >> 1) | ((a & left) << (n-1))
        b = ((s << n & full) | (s >> wrap)) & ~(e | s | gate)
        s ^= b | (b >> n) | ((b << wrap) & full)
        if t >= duration and not (a or b):
            stop = t+1-duration
            break
        if t >= duration+horizon-96:
            moves += a.bit_count()+b.bit_count()
    else:
        stop = 0
    assert not e & s and (e | s) <= full
    assert (e.bit_count(), s.bit_count()) == tuple(x.bit_count() for x in state)
    return (stop, moves), (e, s)


def first():
    yield 'density,seed,open_stop,open_moves,gate_stop,gate_moves'
    for d, i in product((28,32,36,40), range(100)):
        seed = 10000+d*100+i
        st = start(24,d,seed)
        yield ','.join(map(str,[d,seed,*run(24,st,0,48,1152)[0],*run(24,st,1,48,1152)[0]]))


def encode(rows):
    return ('\n'.join(rows)+'\n').encode()


def ahead(n, i, east):
    if east:
        return i+1 if i%n != n-1 else i+1-n
    return (i+n) % (n*n)


def loops(n, state):
    e, s = state
    edges = {i:ahead(n,i,e & (1<<i)) for i in range(n*n) if (e|s) & (1<<i)}
    assert set(edges.values()) <= edges.keys()
    seen, ring = set(), set()
    count = 0
    for i in edges:
        path = {}
        while i not in seen:
            seen.add(i)
            path[i] = len(path)
            i = edges[i]
        if i in path:
            count += 1
            ring.update(list(path)[path[i]:])
    assert ring and len(ring)%n == 0
    return count, ring, set(edges)


def second():
    yield ('size,seed,open_stop,open_moves,gate_stop,gate_moves,cycles,members,'
           'ring_id,ring_stop,ring_moves,any_id,any_stop,any_moves,out_id,out_stop,out_moves')
    for n, base in [(24,20000),(48,30000)]:
        for seed in range(base,base+300):
            st = start(n,40,seed)
            baseline,_ = run(n,st,0,2*n,48*n)
            gate, frozen = run(n,st,1,2*n,48*n)
            row = [n,seed,*baseline,*gate]
            if gate[0]:
                count, ring, cars = loops(n,frozen)
                row.extend([count,len(ring)])
                u = Random(seed+50000).random()
                for pool in (ring,cars,cars-ring):
                    if pool:
                        i = sorted(pool)[int(u*len(pool))]
                        after = tuple(x & ~(1<<i) for x in frozen)
                        result,_ = run(n,after,0,0,48*n)
                        row.extend([i,*result])
            yield ','.join(map(str,row+['']*(17-len(row))))


def scalar(n, state, block, duration, horizon):
    # Independent cell sets and explicit movement, including periodic edges.
    e,s = [{i for i in range(n*n) if bits >> i & 1} for bits in state]
    total = 0
    for t in range(duration+horizon):
        steps = 0
        for group in (e,s):
            busy = e | s
            if block and t < duration:
                busy.add(0)
            pairs = [(i,ahead(n,i,group is e)) for i in group]
            free = [(i,j) for i,j in pairs if j not in busy]
            steps += len(free)
            group.difference_update(i for i,j in free)
            group.update(j for i,j in free)
        if t >= duration and steps == 0:
            return t-duration+1,total
        if t >= duration+horizon-96:
            total += steps
    return 0,total


def check():
    from csv import reader
    from statistics import median
    root = Path(__file__).resolve().parent
    for name, gen in [('first',first),('second',second)]:
        data = encode(gen())
        if data != (root/(name+'.csv')).read_bytes():
            raise ValueError(name)
        rows = [[int(x) if x else None for x in r]
                for r in list(reader(data.decode().splitlines()))[1:]]
        for key in sorted({r[0] for r in rows}):
            group = [r for r in rows if r[0]==key]
            extra = sum(not r[2] and bool(r[4]) for r in group)
            reverse = sum(bool(r[2]) and not r[4] for r in group)
            print(name,key,len(group),'added/reversed',extra,reverse)
            if name == 'first':
                continue
            n = key
            locked = [r for r in group if r[4]]
            threshold = 24*(2*round(n*n//2*.4)-1)
            print('eligible',len(locked),'recoveries',
                  [sum(r[j]==0 and r[j+1]>=threshold for r in locked)
                   for j in (9,12,15)])
            overlap = []
            for r in locked:
                _,frozen = run(n,start(n,40,r[1]),1,2*n,48*n)
                _,ring,_ = loops(n,frozen)
                after = tuple(x & ~(1<<r[8]) for x in frozen)
                outcome,end = run(n,after,0,0,48*n)
                if r[1] in (20000,20144,30050):
                    assert scalar(n,after,0,0,48*n)==outcome
                if outcome[0]:
                    new = loops(n,end)[1]
                    overlap.append(len(new & ring)/len(ring))
            print('ring re-locks',len(overlap),'median rounds',
                  median(r[9] for r in locked if r[9]),'median shared fraction',median(overlap))
    for n,seed in [(24,14097),(24,14098),(48,30298)]:
        for gate in (0,1):
            args = n,start(n,40,seed),gate,2*n,48*n
            assert scalar(*args)==run(*args)[0]
    print('OK 400 + 600')


if __name__ == '__main__':
    check()
