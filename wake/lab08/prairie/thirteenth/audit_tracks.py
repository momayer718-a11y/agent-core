"""Independent position tables and a parity calculation for every rigid yard."""
from collections import Counter
from csv import DictReader
from functools import cache
from fractions import Fraction
from pathlib import Path

PAIRS = (((0,1),(2,3)),((0,2),(1,3)))
ALL = range(4)
FORMS = ('old','other')


def table(name):
    with Path(name+'.csv').open(encoding='utf8',newline='') as f:
        yield from DictReader(f)


def numbers(row,keys):
    return tuple(int(row[k]) for k in keys.split())


def flags(s,d):
    return tuple((s>>k)&1 for k in range(d))


@cache
def physical(L):
    table_out = []
    through = []
    for raw in range(4**L):
        points = flags(raw,2*L)
        exits = []
        masks = []
        for i in ALL:
            route = []
            lane = i
            for layer in range(L):
                for j,pair in enumerate(PAIRS[layer%2]):
                    if lane in pair:
                        slot = 2*layer+j
                        route.append(slot)
                        if points[slot]:
                            lane = pair[1-pair.index(lane)]
                        break
            exits.append(lane)
            masks.append(sum(2**k for k in route))
        table_out.append(tuple(exits))
        through.append(tuple(masks))
    return table_out,through


def types(L):
    # Keep the first element of each pair straight.
    for p in range(2**L):
        yield p,sum(u*2*4**k for k,u in enumerate(flags(p,L)))


def batch(s,L,k,z):
    # Aggregate a whole word, never advance an individual vehicle.
    result = s
    H,Q = k%2,k//2%2
    for r in range(L):
        left,right = flags(s>>(2*r),2)
        j = r%2
        upper = (z>>(1-j))&1
        result ^= (H^upper)<<(2*r)
        result ^= upper<<(2*r+1)
        crossing = (left*H+Q+upper*(left+right+1+H))%2
        z ^= crossing<<j
    return result


def passes(j,e,o):
    f,n,r,w,*sub = o
    solo = f==j!=n
    narrow = solo and e!=j
    abroad = narrow and r==j
    intact = abroad and w!=j
    extra = j not in (e,n,w,*sub)
    return (1,f==j==n,solo,n==j!=f,j!=f and j!=n,narrow,abroad,intact,
            intact and j not in sub,extra and f!=j==r,extra and f==j!=r)


def check():
    tallies = Counter()
    cost = Counter()
    record = Counter()
    detail = Counter()
    fields = tuple(next(table('first')))[3:]
    all_names = (*fields,'one_exit','two_exits','four_exits','with_next','all_next')
    late = Counter()
    seen = set()
    for L in (3,4,5,6):
        out,path = physical(L)
        T = 8 if L==3 else 16
        for a in range(4**L):
            t = out[a][0]
            n = a^path[a][0]
            b = out[n][0]
            record[L,t,b] += 1
            for k in ALL:
                for z in ALL:
                    last = batch(a,L,k,z)
                    if not k and not z:
                        assert last==a
                    for lane in ALL:
                        assert last^path[last][lane]==batch(a,L,(k+1)%4,z^lane)
        for p,a in types(L):
            f0 = batch(a,L,2,0)
            n0 = batch(a,L,1,0)
            D = f0^n0
            b,e = out[n0][0],out[f0][0]
            if not b:
                continue
            seen.add((L,p,b,e,D,T,4,2))
            moves = {(0,0):1}
            for h in range(T):
                nxt = Counter()
                for z in ALL:
                    f,n = batch(a,L,h+2,z),batch(a,L,h+1,z)
                    r,w = (f&~D)|(n&D),(f&D)|(n&~D)
                    alt = [batch(a,L,h+2,z^i) for i in (1,2,3)]
                    values = [out[q][0] for q in (f,n,r,w,*alt)]
                    card = len({values[0],*values[4:]})
                    assert card==2 if L%2 else card in (1,4)
                    for j in ALL:
                        if j==b:
                            continue
                        c = FORMS[int(j!=0)]
                        verdict = passes(j,e,values)
                        if not j:
                            assert verdict[8]==(L==4 and p in (0,1,8,9) and h%4==1 and z==0)
                        g = (L,p,h,c)
                        for field,value in zip(fields,verdict):
                            detail[g,field] += value
                            late[L,h,c,field] += value*4**(L-1)
                        detail[g,'distinct'] = card
                        col = {1:'one_exit',2:'two_exits',4:'four_exits'}[card]
                        late[L,h,c,col] += 4**(L-1)
                        if verdict[8]:
                            for lane in (1,2,3):
                                v,u = f^path[f][lane],n^path[n][lane]
                                sub = [s^path[s][lane] for s in alt]
                                rel = [out[s][0] for s in (v,u,(v&~D)|(u&D),(v&D)|(u&~D),*sub)]
                                assert not passes(j,e,rel)[8]
                        if h<=6:
                            freq = (3**h+(3 if z==0 else -1)*(-1)**h)//4
                            factor = 3**(6-h)*2**L
                            assert freq==sum(v for (x,d),v in moves.items() if x==z)
                            for field,value in zip(fields,verdict):
                                tallies[L,h,c,field] += value*freq*factor
                            if verdict[8] and freq:
                                reroute = sum(out[f][i]!=out[n][i] for i in (1,2,3))
                                for (x,d),v in moves.items():
                                    if x==z:
                                        cost[L,h,c,reroute,d] += v*factor
                    if h<6:
                        for (x,d),v in moves.items():
                            if x==z:
                                for lane in (1,2,3):
                                    nxt[z^lane,d+(out[f][lane]!=out[n][lane])] += v
                moves = nxt
    assert record=={numbers(r,'L t b'):int(r['starts']) for r in table('records')}
    assert cost=={(int(r['L']),int(r['h']),r['claim'],*numbers(r,'other_entries rerouted')):
                  int(r['cases']) for r in table('loss')}
    assert seen=={tuple(map(int,r.values())) for r in table('classes')}
    for r in table('first'):
        for k in fields:
            assert int(r[k])==tallies[int(r['L']),int(r['h']),r['claim'],k]
    for r in table('residues'):
        g = *numbers(r,'L phase h'),r['claim']
        for k in ('distinct',*fields,'with_next','all_next'):
            assert int(r[k])==detail[g,k]
    for r in table('late'):
        for k in all_names:
            assert int(r[k])==late[int(r['L']),int(r['h']),r['claim'],k]
    for r in table('late_avg'):
        for k in all_names[1:]:
            total = Fraction()
            for (L,h,c,key),v in late.items():
                if k==key and r['claim']==c and r['L'] in (str(L),'all'):
                    total += Fraction(v,(8 if L==3 else 16)*2**L)
            assert total==Fraction(r[k])*int(r['starts'])
    print('Parity check passed for all rigid settings, finite counts, costs and limiting weights.',flush=True)
