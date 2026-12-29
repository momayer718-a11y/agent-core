"""Check all single and coupled value equations by sets of common orders."""
from collections import Counter,defaultdict
from fractions import Fraction as F
from functools import cache
from itertools import combinations

from independent import HEAVY,move,parse,read
from check_words import BAGS,TEN,join,profile,clear


def keyed(x,y):
    return (x,y) if x<y else (y,x)


@cache
def endings(x,n):
    # Each column is a bit set for one heavy-only terminal stock.
    if n==0:
        return tuple(int(x==y) for y in BAGS)
    return join((endings(move(x,j)[0],n-1) for j in reversed(HEAVY)),TEN[n-1],10)


def final_sets(L):
    rides = {x:profile(x,L)[0] for x in BAGS}
    post = {}
    for x in BAGS:
        out = Counter()
        for y,mask in zip(BAGS,endings(x,L)):
            out[y] |= mask & ~rides[x]
            out[move(y,1)[0]] |= mask & rides[x]
        post[x] = {y:v for y,v in out.items() if v}
        assert sum(v.bit_count() for v in post[x].values())==10**L
    pair = {}
    for x,y in combinations(BAGS,2):
        mass = Counter()
        for u,a in post[x].items():
            for v,b in post[y].items():
                mass[keyed(u,v)] += (a & b).bit_count()
        assert sum(mass.values())==10**L
        pair[x,y] = (mass,(rides[x]^rides[y]).bit_count())
    return rides,post,pair


def load(name):
    result = defaultdict(dict)
    for z in read(name):
        block = result[int(z['L']),int(z['H'])]
        if name=='potentials':
            key = 'mean' if z['state']=='mean' else parse(z['state'])
            vals = list(z.values())[3:]
        elif name=='meeting':
            key = keyed(parse(z['state_a']),parse(z['state_b']))
            vals = list(z.values())[4:]
        else:
            key = None
            vals = list(z.values())[2:]
        assert key not in block
        block[key] = tuple(map(F,vals))
    return result


@cache
def early(x,y,t):
    # Keep the order of two inventories. Use forward mass propagation.
    w = Counter({(x,y):1})
    for _ in range(t):
        nxt = Counter()
        for (a,b),count in w.items():
            for j in HEAVY:
                nxt[move(a,j)[0],move(b,j)[0]] += count
        w = nxt
    assert sum(w.values())==10**t
    return w


def check_block(L,H,sets,V,W,mkt,future):
    rides,post,pair = sets
    n,D = H-L,10**H
    assert set(V)=={'mean',*BAGS} and not any(V[3,3])
    assert set(W)==set(combinations(BAGS,2))
    for x in BAGS:
        reward = [0]*5
        out = Counter()
        for (u,_),weight in early(x,x,n).items():
            reward[0] += weight*rides[u].bit_count()
            for y,mask in post[u].items():
                out[y] += weight*mask.bit_count()
        assert sum(out.values())==D
        for t in range(H):
            for (a,_),count in early(x,x,t).items():
                for job in HEAVY:
                    i = job//10
                    if i in a:
                        reward[1+i] += count*10**(H-t-1)
        for k,r in enumerate(reward):
            assert D*(V[x][k]+V['mean'][k])==r+sum(v*V[y][k] for y,v in out.items())
    for (x,y),(meet,different) in W.items():
        assert meet>=1 and 0<=different<=meet
        next_states = Counter()
        changed = 0
        for (a,b),weight in early(x,y,n).items():
            if a==b:
                continue
            choices,discord = pair[keyed(a,b)]
            changed += weight*discord
            for (u,v),m in choices.items():
                if u!=v:
                    next_states[u,v] += m*weight
        assert D*meet==D+sum(m*W[key][0] for key,m in next_states.items())
        assert D*different==changed+sum(m*W[key][1] for key,m in next_states.items())
    x,y = (1,1),(0,1)
    a_only = b_only = both = same = 0
    for (u,v),weight in early(x,y,n).items():
        a,b = rides[u],rides[v]
        a_only += weight*(a & ~b).bit_count()
        b_only += weight*(b & ~a).bit_count()
        both += weight*(a & b).bit_count()
        same += weight*sum((mask & post[v].get(z,0)).bit_count() for z,mask in post[u].items())
    assert mkt==(D,a_only,b_only,both,D-a_only-b_only-both,same)
    gap = [a-b for a,b in zip(V[x],V[y])]
    time,loss = W[keyed(x,y)]
    assert future==(time,(loss+gap[0])/2,(loss-gap[0])/2,*gap,V['mean'][0])
    assert gap[2]-gap[1]==2*(1+gap[0])


def audit():
    V,W,M,G = map(load,('potentials','meeting','market','future'))
    cells = {(L,L+j) for j in range(1,6) for L in (3,4,5)}
    assert V.keys()==W.keys()==M.keys()==G.keys()==cells
    for L in (3,4,5):
        sets = final_sets(L)
        for H in range(L+1,L+6):
            key = L,H
            check_block(L,H,sets,V[key],W[key],M[key][None],G[key][None])
    early.cache_clear()
    endings.cache_clear()
    clear()
    return len(cells),sum(len(z) for z in W.values())


if __name__=='__main__':
    print(audit())
