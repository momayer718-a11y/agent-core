"""Independent word sets. A bit denotes one fully labelled suffix."""
from collections import Counter
from functools import cache
from itertools import combinations_with_replacement,groupby
from pathlib import Path

from independent import (read,HEAVY,move,put,without,available,ACCESS,STAMP,LAST,
                         parse,numbers)

TEN = tuple(10**i for i in range(6))
ONES = tuple((1 << size)-1 for size in TEN)
DIGIT = {job:i for i,job in enumerate(HEAVY)}
BAGS = tuple(combinations_with_replacement(range(4),2))


def join(branches,width,columns):
    result = [0]*columns
    for branch in branches:
        for j,x in enumerate(branch):
            result[j] = (result[j] << width) | x
    return tuple(result)


@cache
def profile(start,m,g=0,count=0):
    # Terminal service, active bridge, unique mark, pivotal bridge, graft.
    if m==0:
        can = available(start,g)
        return (can,int(count>0),int(count==1),
                int(can and not available(start,g & ~LAST)),available(start,g | LAST))
    def blocks():
        for j in reversed(HEAVY):
            stock,edge = move(start,j)
            yield profile(stock,m-1,g|edge,min(2,count+(edge==LAST)))
    return join(blocks(),TEN[m-1],5)


def next_phase(p,j,live,dock):
    if live and not dock and 0<=p<3:
        return p+1 if (13,32,21)[p]==j else -1
    return p


@cache
def endings(live,dock,p,m):
    if not m or p in (-1,3):
        return tuple(ONES[m] if result==p else 0 for result in (-1,0,1,2,3))
    def blocks():
        for j in reversed(HEAVY):
            x,a = move(live,j)
            y,b = move(dock,j)
            yield endings(x,y,next_phase(p,j,a,b),m-1)
    return join(blocks(),TEN[m-1],5)


def arms(live):
    dock = without(live,1)
    return (live,put(dock,0),put(dock,2),put(dock,3),dock,0)


@cache
def forward(scene,j):
    a,b,c,d,e,p = scene
    u,x = move(a,j)
    v,y = move(e,j)
    return u,move(b,j)[0],move(c,j)[0],move(d,j)[0],v,next_phase(p,j,x,y)


def layers(scene,L):
    a,b,c,d,e,p = scene
    hits = endings(a,e,p,L)
    if p in (-1,3):
        return hits+(0,)*4
    live,shut,left,right,hold = [profile(z,L) for z in scene[:5]]
    single = hits[-1] & live[2] & ~(shut[1] | hold[1])
    usable = single & live[0] & ~(shut[0] | hold[0])
    relies = usable & live[3] & shut[4] & hold[4]
    # If the intercepted 13 lies inside the suffix, a bypass must remain.
    assert p>0 or not relies
    specific = relies & ~(left[0] | right[0] | left[1] | right[1])
    return hits+(single,usable,relies,specific)


def initial(b):
    # Generate the two designated heavy crossings from actual inventories.
    pre = put(put(b,0),0)
    source = move(move(pre,2)[0],21)[0]
    live = move(source,1)[0]
    answer = arms(live)
    assert answer[1]==source
    return answer


def raw_cell(L,stage):
    histogram = [0]*9
    for scene,weight in stage.items():
        for i,v in enumerate(layers(scene,L)):
            histogram[i] += weight*v.bit_count()
    return histogram


def at_start(L,stage,k):
    same = 0
    grouped = Counter()
    for z,count in stage.items():
        live,closed,x,y,base = [profile(stock,L)[0] for stock in z[:5]]
        same += count*(live & closed & x & y & ~base).bit_count()
        for j in range(8):
            mask = ONES[L]
            for i,bits in enumerate((live,closed,base)):
                mask &= bits if j & (1<<i) else ~bits
            grouped[j&1,(j>>1)&1,(j>>2)&1] += count*mask.bit_count()
    expected = {(int(z['live']),int(z['blocked']),int(z['dock'])):int(z['cases'])
                for z in read('access') if int(z['K'])==k and int(z['L'])==L}
    assert grouped==Counter(expected), (grouped,expected)
    return same


def cells():
    all_rows = {(int(v['K']),int(v['L']),int(v['H'])):v for name in ('first','later')
                for v in read(name)}
    keys = 'deviated pending0 pending1 pending2 loop survives usable depends specific'.split()
    for k in range(3):
        stage = Counter(initial(b) for b in combinations_with_replacement(range(4),k))
        for s in range(6):
            for L in (3,4,5):
                row = all_rows[k,L,L+s]
                counts = raw_cell(L,stage)
                assert sum(counts[:5])==int(row['total'])
                assert counts==[int(row[key]) for key in keys], (row,counts)
                if not s:
                    assert at_start(L,stage,k)==int(row['all_sites'])
            if s<5:
                nxt = Counter()
                for z,count in stage.items():
                    for j in HEAVY:
                        nxt[forward(z,j)] += count
                stage = nxt
        forward.cache_clear()
    return len(all_rows)


@cache
def eligible(z,L):
    if z[-1] not in (1,2):
        return 0
    return layers(z,L)[-1]


def is_case(live,word,L):
    z = arms(live)
    for j in word[:-L]:
        z = forward(z,j)
    rank = 0
    for j in word[-L:]:
        rank = rank*10 + DIGIT[j]
    return bool((eligible(z,L) >> rank)&1)


def unpack(name):
    # Write the decimal order rank with H digits, leaving the fleet index
    # in front. No calls to the encoder or the primary record iterator.
    seen = 0
    for line in Path(name+'.txt').read_text().splitlines():
        if line.startswith('cell'):
            assert not seen
            k,L,H,seen = map(int,line.split()[1:])
            choices = sorted(combinations_with_replacement(range(4),k),
                             key=lambda b:tuple(b.count(i) for i in range(4)))
            pos = -1
        else:
            for rr in numbers(line):
                assert rr>0 and seen
                seen -= 1
                pos += rr
                code = str(pos).zfill(H+1)
                yield k,L,H,choices[int(code[:-H])],tuple(HEAVY[int(x)] for x in code[-H:])
    assert not seen


def covers():
    found = Counter()
    for k,L,H,b,word in unpack('cohort'):
        assert is_case(initial(b)[0],word,L)
        found[k,L,H] += 1
    assert dict(found)=={(int(z['K']),int(z['L']),int(z['H'])):int(z['specific'])
                   for z in read('later') if int(z['specific'])}
    return sum(found.values())


def clear():
    for f in (eligible,profile,endings,forward):
        f.cache_clear()


@cache
def daily(cars,m,g=0):
    # Seven columns per day, each a bit set of complete orders.
    # Heavy jobs followed by the six unordered connectivity tests.
    if m==0:
        return ()
    def descendants():
        old = (STAMP[2] if m>=3 else 0) | (LAST if m>=2 else 0)
        all_words = ONES[m-1]
        for j in reversed(HEAVY):
            z,e = move(cars,j)
            reach = ACCESS[g | e | old]
            fields = (e,*(reach & 2**k for k in range(6)))
            yield (*(all_words if v else 0 for v in fields),*daily(z,m-1,g|e))
    return join(descendants(),TEN[m-1],7*m)


def costs():
    # Compare every day of every H=L word. Masks support counts for both
    # whole histories with any loss and individual orders or pair-days.
    from independent import union
    expected = Counter()
    for file,width in (('layers',4),('access',6)):
        for r in read(file):
            index = tuple(int(v) if k!='stage' else v for k,v in list(r.items())[:width])
            for i,item in enumerate(list(r.values())[width:]):
                expected[index,i] = int(item)
    reported = Counter()
    for k in range(3):
        for L in (3,4,5):
            for b in combinations_with_replacement(range(4),k):
                scene = initial(b)
                live,shut,dock = (profile(scene[i],L)[0] for i in (0,1,4))
                stage_masks = (ONES[L],)+layers(scene,L)[4:]
                subsets = dict(zip(('all','loop','survives','usable','depends','specific'),
                                    stage_masks))
                for z in range(8):
                    match = ONES[L]
                    key = tuple((z>>i)&1 for i in range(3))
                    for flag,items in zip(key,(live,shut,dock)):
                        match &= items if flag else ~items
                    subsets[key] = match
                left,right = (daily(x,L) for x in scene[:2])
                clear_bits = ONES[L]
                gains,losses = [],[]
                better,worse = [],[]
                for i,(x,y) in enumerate(zip(left,right)):
                    if i%7==0:
                        gains.append(x & ~y)
                        losses.append(y & ~x)
                    elif i%7==1:
                        clear_bits &= x
                    else:
                        better.append(x & ~y)
                        worse.append(y & ~x)
                fields = [[ONES[L]],[clear_bits],[profile(scene[0],L)[3]],
                          [union(losses)],[union(gains)],losses,gains,worse,better,
                          [union(worse)],[union(better)]]
                for category,bits in subsets.items():
                    item = category if isinstance(category,tuple) else (category,)
                    head = (k,L,L,*item)
                    for i,tests in enumerate(fields):
                        reported[head,i] += sum((bits & f).bit_count() for f in tests)
        daily.cache_clear()
    assert reported==expected
    return len(expected)


if __name__=='__main__':
    print(cells(),costs(),covers())
