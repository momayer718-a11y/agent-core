"""A second calculation. No imports from the trajectory generators.

Binary words are stored with time zero in the low bit. While a contact holds,
move directly to the first unequal bit. Classify complete records by the set
of slip times, independently of the moving clamp and the rotor integration.
"""
from collections import Counter
import csv
from functools import lru_cache
from itertools import product
from math import gcd
from pathlib import Path


def read(name):
    with Path(name+'.csv').open() as f:
        stream = csv.reader(f)
        next(stream)
        yield from stream


def numbers(name):
    for row in read(name):
        yield tuple(int(x) if x else None for x in row)


def compare(stream, values):
    actual = next(stream)
    wanted = ['' if x is None else str(x) for x in values]
    assert actual == wanted, (actual,wanted)


def result(i,k,j,d):
    return (('both','site'),('lag','neither'))[i != j][k != d]


def first(x):
    return (x & -x).bit_length()-1 if x else 10**8


@lru_cache(maxsize=8192)
def extend(x, width):
    return int((x*((width+len(x)-1)//len(x)))[:width][::-1], 2)


def patterns(a,b):
    for n in range(a,b+1):
        for i in range(1 << n):
            x = format(i,'0'+str(n)+'b')
            if (x+x).find(x,1) == n:
                yield x


def press(own, remote):
    m = len(remote)
    t = 0
    while ((own >> (t-t//m)) ^ (remote[t % m] >> t)) & 1:
        t += 1
    return t+1


def event(own, remote, s, j, d, span, width, shadow=0):
    """Jump between unequal bits, certifying equality from the periodic tails."""
    m = len(remote)
    t = mark = past = history = 0
    while True:
        k,i = divmod(mark,m)
        boundary = max(t,s+1+max(k,d)) + span[i]
        assert boundary <= width
        conflict = ((own << k) ^ remote[i]) >> t
        end = t + first(conflict)
        forever = end >= boundary
        if i == j and not past:
            # The final contact contributes only its entry instant to this flag.
            past = int(t + first((shadow ^ remote[j]) >> t) <= (t if forever else end))
        if forever:
            next_start = max(t,s+d)+1
            wait = first((shadow ^ remote[j]) >> next_start)
            return i,k,t,history,past,wait
        history |= 1 << end
        mark += 1
        t = end+1


def simple(x,m,d,j,y,q):
    n = len(x)
    width = 4096
    old = extend(x,width)
    original = extend(''.join(x[(t-d)%n] for t in range(n)),width)
    external = extend(y,width)
    ports = [external]*m
    ports[j] = original
    s = press(old,ports)
    if q > 0:
        period = n*q
        marks = ((1 << (width + period - width%period))-1) // ((1 << period)-1)
        span = period + len(y)
    else:
        marks = int(q == 0)
        span = 2*n
    marks <<= s
    ports[j] ^= marks << d
    i,k,t,h,_,_ = event(old ^ marks,ports,s,j,d,[max(span,2*n*q)]*m,width)
    if q <= 0:
        before = (h & ((1 << (s+d))-1)).bit_count()
        return (s,int(before%m == j),i,k,t,result(i,k,j,d))
    return (s,i,k,t,result(i,k,j,d))


def growing(x,m,d,j,y):
    """Feed is represented only by the set of past return times and a gap."""
    n = len(x)
    old = extend(x,256)
    ports = [extend(y,256)]*m
    ports[j] = extend(''.join(x[(t-d)%n] for t in range(n)),256)
    s = press(old,ports)
    data = []
    wait = None
    for policy in ('joint','slip','free'):
        due = s
        gap = 2*n
        marks = set()
        entry = index = added = 0
        changed = s
        for t in range(8192):
            k,i = divmod(index,m)
            if (i,k) == (j,d):
                if policy == 'joint':
                    start = max(entry,s+d)+1
                    while due < start-d:
                        marks.add(due)
                        gap += n
                        due += gap
                    wait = min(z for z in marks | {due} if z >= start-d) + d - start
                break
            if policy == 'slip' and t >= max(entry,changed+d) + 2*gap:
                break
            if t == due:
                marks.add(t)
            own = (x[(t-k)%n] == '1') ^ (t-k in marks)
            remote = ((x[(t-d)%n] == '1') ^ (t-d in marks)) if i == j else y[t%len(y)] == '1'
            same = own == remote
            if t == due:
                if policy == 'free' or (policy == 'joint') == same:
                    gap += n
                    changed = t
                due += gap
            if not same:
                entry, added = t+1, gap//n-2
                index += 1
        else:
            raise AssertionError('timeout')
        data.extend([s,i,k,entry,added,result(i,k,j,d)])
    return (*data,wait)


def check_belts():
    once = read('once')
    tables = {key:read(key) for key in ('twin','short0','short1','equal','grow_twin','grow_equal')}
    counts = Counter()
    for x in patterns(2,5):
        n = len(x)
        for m in range(2,6):
            for d,j in product(range(4*n),range(m)):
                y = ''.join(x[(t-d)%n] for t in range(n))
                key = x,m,d,j
                compare(once,(*key,*simple(*key,y,0),*simple(*key,y,-1)))
                counts['once'] += 1
                for q in (1,2):
                    compare(tables['twin'],(*key,q,'-',*simple(*key,y,q)))
                    counts['fixed'] += 1
                compare(tables['grow_twin'],(*key,'-',*growing(*key,y)))
                counts['growth'] += 1
        if n <= 4:
            others = list(patterns(1,2*n-1))
            for d,j,y in product(range(4*n),range(2),others):
                key = x,2,d,j
                compare(tables['short'+str(j)],(*key,2,y,*simple(*key,y,2)))
                counts['fixed'] += 1
        for d,j,h in product(range(4*n),range(3),range(2*n)):
            base = x+x
            y = base[:h] + str(1-int(base[h])) + base[h+1:]
            key = x,3,d,j
            compare(tables['equal'],(*key,2,h,*simple(*key,y,2)))
            compare(tables['grow_equal'],(*key,h,*growing(*key,y)))
            counts['fixed'] += 1
            counts['growth'] += 1
    assert all(next(r,None) is None for r in [once,*tables.values()])
    assert counts == {'once':12320,'fixed':145632,'growth':36416}, counts
    print('independent contacts',dict(counts),flush=True)



WIDTH = 768


@lru_cache(maxsize=16384)
def spin(n,r,h,z=0,w=0,s=0):
    """Summed torque in closed form, followed by periodic binary extension."""
    onset = s+h if s else 0
    delta = (2 if s & 1 else -2) if s else 0
    word = 0
    for t in range(onset+2*n):
        theta = r + (t-h)//2 + 1 + z + w*(t+1) + delta*max(0,t-h-s+1)
        word |= int(2*(theta % n) < n) << t
    tail = (word >> onset) << (onset+2*n)
    while tail and tail.bit_length() <= WIDTH+2*n:
        word |= tail
        tail <<= 2*n
    return word


def rotors(n,r,d,j,a,b,z=0,f=-1,w=0,c=0,flip=True,swap_site=False):
    base = spin(n,r,0)
    ports = [spin(n,r,a),spin(n,r,b)]
    unforced = spin(n,r,d,z)
    ports.insert(j,unforced)
    if f != -1:
        ports[f] = spin(n,r,0,c,w)
    s = press(base,ports)
    if flip:
        base = spin(n,r,0,s=s)
        ports[j] = spin(n,r,d,z,0,s)
    i,k,t,history,past,wait = event(base,ports,s,j,d,(2*n,)*3,WIDTH,unforced)
    visible = first(ports[j] ^ unforced)
    visible = -1 if visible >= WIDTH else visible - s - d
    allow_swap = flip and i == j and (swap_site or k == d)
    wait = (-1 if wait >= 2*n else wait) if allow_swap else None
    return (s,i,k,t,result(i,k,j,d),visible,wait,past), history


def check_wheels():
    sync = read('wheel_sync')
    whole = predicted = 0
    for n in range(2,17):
        for r,d,j in product(range(n),range(4*n),range(3)):
            key = n,r,d,j,d,d
            test,_ = rotors(*key)
            plain,_ = rotors(*key,flip=False)
            compare(sync,(*key,*test,*plain[:5]))
            if n >= 8 and n%2 == 0 and gcd(n,15)==1 and d < 2*n:
                assert test[4] == 'both' and test[6] >= 0
                predicted += 1
            whole += 1
    assert next(sync,None) is None and (whole,predicted) == (17940,3096)
    for j in range(3):
        mix = read('wheel_mix'+str(j))
        for r,d,a,b in product(range(8),range(16),range(16),range(16)):
            key = 8,r,d,j,a,b
            test,_ = rotors(*key)
            compare(mix,(*key,*test))
            assert test[4] == 'both' and test[6] >= 0
        assert next(mix,None) is None
    print('independent inertia',whole,predicted,98304,flush=True)


def check_offsets():
    classes = numbers('classes')
    sizes = Counter()
    ncases = limit = 0
    extra = Counter()
    waits = Counter()
    latest = 0
    for r in range(8):
        source = numbers('phase'+str(r))
        for j,a,b in product(range(3),range(16),range(16)):
            cells = {}
            for d,z in product(range(16),range(8)):
                data, bits = rotors(8,r,d,j,a,b,z,swap_site=True)
                s,i,k,t,_,_,wait,_ = data
                # In the unperturbed wheel, adding one sector is a two-tick advance.
                phases = [a,b]
                phases.insert(j,(d-2*z)%16)
                plain = min(phases)
                bucket = cells.setdefault(bits,(len(cells),Counter()))
                bucket[1][d] += 1
                want = j,a,b,d,z,s,i,k,t,wait,phases.index(plain),plain,bucket[0]
                got = next(source)
                assert got == want,(r,got,want)
                assert i == j and (k == d) == (z == 0)
                g = 5 if s % 2 else -3
                assert (d-k)%2 == 0 and (g*((d-k)//2)-z)%8 == 0
                waits[wait] += 1
                latest = max(latest,t)
                extra['first elsewhere'] += ((s-1)%3 != j)
                extra['continued growth'] += (k > (s-1)//3)
                extra['different body'] += ((i,k) != (phases.index(plain),plain))
                extra['same length'] += (k == plain)
                extra['longer'] += (k > plain)
                extra['shorter'] += (k < plain)
                extra['started at zero in control'] += (k > 0 and plain == 0)
                ncases += 1
            hist = [sum(by_d.values()) for _,by_d in cells.values()]
            sizes.update(hist)
            best = sum(max(by_d.values()) for _,by_d in cells.values())
            limit += best
            assert next(classes) == (r,j,a,b,len(hist),hist.count(1),max(hist),best,0)
        assert next(source,None) is None
    assert ncases == 786432 and next(classes,None) is None
    assert dict(numbers('sizes')) == dict(sizes)
    assert latest == 146 and waits == {0:401508,1:207482,2:123136,3:54306}
    assert extra == {'first elsewhere':524288,'continued growth':774884,
                     'different body':683752,'same length':127706,
                     'longer':588012,'shorter':70714,'started at zero in control':130330}
    print('independent angles',ncases,'optimal',limit,flush=True)
    for w,file in ((-2,'negative'),(2,'positive')):
        speed = numbers(file)
        for r,j,f,c,d,z in product(range(8),range(3),range(3),range(8),range(16),range(8)):
            if j == f:
                continue
            data,_ = rotors(8,r,d,j,0,0,z,f,w,c,swap_site=True)
            assert next(speed) == (r,j,f,c,d,z,*data[:4],data[6])
        assert next(speed,None) is None
    print('independent initial speeds',98304,flush=True)


def check():
    check_belts()
    check_wheels()
    check_offsets()


if __name__ == '__main__':
    check()
