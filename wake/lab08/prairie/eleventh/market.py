"""Common independent demand streams after the first real or interrupted transfer."""
from itertools import combinations

from carts import JOBS,LINKS,EDGE,ship,backgrounds,show,table
from exact import solve,ratio

STOCK = tuple(backgrounds(2))
N = len(STOCK)
PAIR = tuple(combinations(range(N),2))
LEFT = STOCK.index((0,2,0,0))
RIGHT = STOCK.index((1,1,0,0))
TRANSIT = tuple(STOCK.index(ship(s,(0,1))[0]) for s in STOCK)
STEP = tuple(tuple(STOCK.index(ship(s,j)[0]) for s in STOCK) for j in JOBS)
INDEX = {t:i for i,(a,b) in enumerate(PAIR) for t in ((a,b),(b,a))}
SOURCE = INDEX[LEFT,RIGHT]


def totals(blocks,width):
    ans = [0]*width
    for row in blocks:
        for j,x in enumerate(row):
            ans[j] += x
    return ans


def suffix(L):
    # Enumerate each common last L-word, from every possible pair of starts.
    D = len(JOBS)**L
    matrix = [[0]*N for _ in STOCK]
    reward = [[0]*5 for _ in STOCK]
    vectors = []
    for start in range(N):
        res = bytearray()
        loads = [0]*4

        def visit(i,graph,m):
            if m==0:
                success = int(bool(STOCK[i][0] and LINKS[graph]&1))
                nxt = TRANSIT[i] if success else i
                matrix[start][nxt] += 1
                pay = reward[start]
                pay[0] += success
                for k,t in enumerate(loads):
                    pay[k+1] += t
                res.append(nxt+N*success)
                return
            for j,(a,b) in enumerate(JOBS):
                nxt = STEP[j][i]
                if nxt==i:
                    visit(i,graph,m-1)
                else:
                    loads[a] += 1
                    visit(nxt,graph | EDGE[a,b],m-1)
                    loads[a] -= 1
        visit(start,0,L)
        assert len(res)==D
        vectors.append(res)
    joint = [[0]*len(PAIR) for _ in PAIR]
    discord = []
    for row,(a,b) in zip(joint,PAIR):
        different = 0
        for x,y in zip(vectors[a],vectors[b]):
            different += (x>=N)!=(y>=N)
            u,v = x%N,y%N
            if u!=v:
                row[INDEX[u,v]] += 1
        discord.append(different)
    return D,matrix,reward,joint,discord


def prepend(bundle):
    D,T,R,Q,E = bundle
    matrix,rewards,joint,disagree = [],[],[],[]
    for a in range(N):
        dest = [col[a] for col in STEP]
        matrix.append(totals((T[d] for d in dest),N))
        pay = totals((R[d] for d in dest),5)
        for d,(u,_) in zip(dest,JOBS):
            pay[u+1] += D*(d!=a)
        rewards.append(pay)
    for a,b in PAIR:
        dest = [INDEX[j[a],j[b]] for j in STEP if j[a]!=j[b]]
        joint.append(totals((Q[d] for d in dest),len(PAIR)))
        disagree.append(sum(E[d] for d in dest))
    return D*len(JOBS),matrix,rewards,joint,disagree


def cell(L,H,bundle):
    D,T,R,Q,E = bundle
    assert D==10**H and all(sum(row)==D for row in T)
    assert all(sum(row)<=D for row in Q)
    # V[0]=0. Last column gives the stationary reward per block.
    P = [[D*(i==j)-row[j] for j in range(1,N)]+[D] for i,row in enumerate(T)]
    solution = solve(P,R)
    rate = solution[-1]
    V = [[0]*5]+solution[:-1]
    X = [[D*(i==j)-v for j,v in enumerate(row)] for i,row in enumerate(Q)]
    B = solve(X,[[D,e] for e in E])
    assert all(0<=d<=t for t,d in B)
    # Joint states need no order for absolute disagreements or meeting time.
    # Signed rewards follow from the two marginal potentials.
    t,d = B[SOURCE]
    diff = [x-y for x,y in zip(V[LEFT],V[RIGHT])]
    gain,loss = (d+diff[0])/2,(d-diff[0])/2
    assert min(gain,loss)>=0 and diff[2]-diff[1]==2*(1+diff[0])
    r,s = R[LEFT][0],R[RIGHT][0]
    e = E[SOURCE]
    assert (r+s-e)%2==0
    both = (r+s-e)//2
    first = (L,H,D,r-both,s-both,both,D-r-s+both,D-sum(Q[SOURCE]))
    assert min(first[3:])>=0
    future = (L,H,*map(ratio,(t,gain,loss,*diff,rate[0])))
    marginal = [(L,H,show(state),*map(ratio,row)) for state,row in zip(STOCK,V)]
    marginal.append((L,H,'mean',*map(ratio,rate)))
    pairs = [(L,H,show(STOCK[a]),show(STOCK[b]),ratio(t),ratio(d))
             for (a,b),(t,d) in zip(PAIR,B)]
    return first,future,marginal,pairs


def markets():
    first,forecasts,values,clocks = [],[],[],[]
    for L in (3,4,5):
        bundle = suffix(L)
        for H in range(L+1,L+6):
            bundle = prepend(bundle)
            a,b,c,d = cell(L,H,bundle)
            first.append(a)
            forecasts.append(b)
            values.extend(c)
            clocks.extend(d)
    return {
        'market.csv':table('L,H,words,live_only,blocked_only,both,neither,same_stock',first),
        'future.csv':table('L,H,meet,extra,missed,net,from0,from1,from2,from3,rate',forecasts),
        'potentials.csv':table('L,H,state,light,from0,from1,from2,from3',values),
        'meeting.csv':table('L,H,state_a,state_b,meet,different',clocks)}


if __name__=='__main__':
    print(markets()['market.csv'])
