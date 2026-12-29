"""Local experiment, in Python. Reconstruct from the all-dry state, using film ages."""
from collections import Counter
from functools import lru_cache
import sys
from tiles import starts
from world import read, table, compare

CAP = 4096
HEADER = ('board draw life phase dry wet side born absent writer gap reader equal a_on b_on '
          'b_off b_one side_skip a_other b_other ab ba effect level')


@lru_cache(maxsize=None)
def reflect(n, p, bit):
    tile, face = divmod(p,4)
    y, x = divmod(tile,n)
    turn = ((3,2,1,0),(1,0,3,2))[bit][face]
    dy, dx = ((0,1),(1,0),(0,-1),(-1,0))[turn]
    return 4*(((y+dy)%n)*n+(x+dx)%n)+turn


def at(s, e):
    return sum(1<<j for j,p in enumerate(s[0]) if p//4 == e)


def simulation(n, board, poses, life):
    initial = (tuple(poses), (life,)*(n*n))
    mirrors = [(board >> k)&1 for k in range(n*n)]
    def move(s, cover=-1, skip=-1):
        pair, ages = s
        out = []
        next_age = [a+(a<life) for a in ages]
        for p in pair:
            k = p//4
            bit = int(ages[k]<life and k!=cover)
            out.append(reflect(n,p,mirrors[k]^bit))
            if k != skip:
                next_age[k] = 0
        return tuple(out), tuple(next_age)
    def path(s, cover=-1, stop=-1, budget=CAP):
        seen = {}
        states = []
        while s not in seen:
            if stop >= 0 and s[1][stop] == life:
                return states+[s],[]
            if len(states) == budget:
                return states,[]
            seen[s] = len(states)
            states.append(s)
            s = move(s,cover=cover)
        j = seen[s]
        return states[:j],states[j:]
    def dry(run, k):
        pre, ring = run
        return next((i for i,t in enumerate(pre+ring) if t[1][k]==life), -1 if ring else -2)
    def linked(ring, src, dst):
        ds = [dry(path(s,cover=src,stop=dst),dst) for s in ring if at(s,src)]
        if -2 in ds:
            return -2
        return int(bool(ds) and min(ds)>0)
    return initial,move,path,dry,linked


def past(v, n=4, raw=None, a=0):
    mask, draw, life, phase, head, period, d, w, helpers, fresh = v
    poses = divmod(starts(mask)[draw] if raw is None else raw,4*n*n)
    initial, move, path, dry, linked = simulation(n, mask, poses, life)
    pre, ring = path(initial)
    assert (len(pre),len(ring)) == (head,period)
    assert dry(([],ring),a)==-1 and linked(ring,a,a)==1
    s = ring[phase]
    assert at(s,a) in (1,2)
    x = [s]
    for j in range(w+1):
        u = move(x[-1],skip=a if j==0 else -1)
        assert (u[1][a]==life)==(d<=j<w)
        x.append(u)
    roles = []
    for b in range(n*n):
        if b==a or x[w][1][b]==life or x[w+1][1][b]==life:
            continue
        i = w
        while i>0 and x[i][1][b]<life:
            i -= 1
        if i<d or x[i][1][b]<life:
            continue
        z = x[i+1]
        for j in range(i+1,w+1):
            z = move(z,cover=b)
            if z[1][a]<life:
                break
        else:
            roles.append((b,i,int(all(s[1][b]==life for s in ring))))
    assert sum(1<<b for b,i,absent in roles)==helpers
    assert sum(1<<b for b,i,absent in roles if absent)==fresh
    return x,roles,move,path,dry,linked


def classify(v, n=4, raw=None, a=0):
    mask, draw, life, phase, head, period, d, w, *_ = v
    x,roles,move,path,dry,linked = past(v,n,raw,a)
    on = x[-1]
    off = move(x[-2],skip=a)
    yes,no = path(on),path(off)
    writer = at(x[-2],a)
    assert writer>0
    side = next((p//4 for p in x[-2][0] if p//4!=a),-1)
    equal = 0
    gap, reader = -1,0
    u,h = on,off
    stop = []
    for k in range(1,life+1):
        assert u[0]==h[0] and all(x==y or j==a for j,(x,y) in enumerate(zip(u[1],h[1])))
        stop.append(u)
        r = at(u,a)
        if r:
            gap,reader = k,r
            ux,hx = move(u),move(h)
            assert ux[1]==hx[1] and ux[0]!=hx[0] and move(u,cover=a)==hx
            equal = 1
            u,h = ux,hx
            break
        u,h = move(u),move(h)
    if gap<0:
        assert u==h
        single = yes
    else:
        fr,rr = path(h,budget=CAP-gap)
        single = stop+fr,rr
    other = path(move(x[-2],skip=side)) if side>=0 else None
    for b,born,absent in roles:
        ya,yr,nr,sr = dry(yes,a),dry(yes,b),dry(no,b),dry(single,b)
        assert nr==sr or -2 in (nr,sr)
        ca,cr = (dry(other,a),dry(other,b)) if other is not None else (-3,-3)
        ab = ba = -1
        if ya==yr==-1:
            ab = linked(yes[1],a,b)
            ba = linked(yes[1],b,a)
        label = compare(yr,nr)
        level = 0
        if label=='saved' and ya==-1 and sr>0 and equal and ab==ba==1:
            level = 1
            if absent:
                level = 2
                if ca==cr==-1:
                    level = 3
                    if writer in (1,2) and reader==3-writer:
                        level = 4
        yield (mask,draw,life,phase,d,w,b,born,absent,writer,gap,reader,equal,ya,yr,nr,
               sr,side,ca,cr,ab,ba,label,level)


def summary(rows):
    print('All, new, types, ranks',len(rows),sum(r[8] for r in rows),
          Counter(r[-2] for r in rows),Counter(r[-1] for r in rows))
    print('Unknown',sum(-2 in r[13:-2] for r in rows))
    print('First main',sorted(rows,key=lambda r:(-r[-1],*r[:4],r[6]))[:1])
    print('First adverse',sorted((r for r in rows if r[-2]=='lost'),
                                 key=lambda r:(-r[8],*r[:4],r[6]))[:1])


def run(write=False):
    rows = [r for v in read('turn.csv') for r in classify(tuple(map(int,v.values())))]
    table('loop.csv',HEADER,rows,write)
    assert sum(int(v['causal']) for v in read('local.csv'))==len(rows)
    summary(rows)


if __name__=='__main__':
    run('--write' in sys.argv)
