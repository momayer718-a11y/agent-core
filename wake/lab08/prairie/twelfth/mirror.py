"""The other cam has its own feeder orders and falling loads.
Use backward equations after removing exact holding transitions.
"""
from collections import Counter
from fractions import Fraction as F
from functools import cache

from dock import START,contact,inlet,csv
from settle import row

LOCAL = (*START,0,0,-1)
REMOTE = START
FIELDS = ('local_first','same_night','other_first','empty_gap','empty_right',
          'seen_right','right','ceiling','shaft_rate','other_rate',
          'local_wait','other_wait','settle_days')


@cache
def remote(z,j,d):
    if isinstance(z,int):
        return max(0,z-1)
    nxt,got = contact(z,1,inlet(j,0,(1,1),1),3,9)
    return d if nxt[3]==9 else nxt


@cache
def local(z,j,external,m,k,d):
    # Two independently moving feeder wheels. The label m is used only
    # to connect the input phases to the two rods.
    cam = 1 if z[6]<0 else -1
    own = -1 if z[6]==0 else 1
    y = inlet(j,m,(1,1),own,external)
    x,g = contact(z[:4],cam,y,3,k)
    stop = list(z[4:6])
    rods = []
    for i,u in enumerate(y):
        if not stop[i] and z[i]*cam*u==-3:
            stop[i] = -cam*u
            assert g!=1<<i
        rods.append(max(-3+(stop[i]==1),min(3-(stop[i]==-1),x[i])))
    a,b = rods
    seat = z[2] if abs(a)==abs(b) else int(abs(b)>abs(a))
    lag = (d if x[3]==k else -1) if z[6]<0 else max(0,z[6]-1)
    return a,b,seat,x[3],*stop,lag


def done(z,r):
    return (r==0 and z[6]==0 and
            all(z[i]==3-(z[i+4]==-1) for i in (0,1)))


def branches(r):
    # r is twice the daily copy probability. The daily joint mass is 32.
    return [(a,b,2-r+4*r*(a==b)) for a in range(4) for b in range(4)
            if r<2 or a==b]


def one(m,k,d,r):
    pairs = branches(r)
    single = [(a,0,8) for a in range(4)]

    @cache
    def visit(a,b):
        if done(a,b):
            correct = int(a[2]==m)
            return correct,1,correct,0,0,0,0,0,0
        x = a[6]<0
        y = type(b) is tuple
        nxt = Counter()
        early = int((a[6]==0)!=(b==0))
        phase = -1 if b==0 else 1
        for i,j,w in pairs if y else single:
            u,v = local(a,i,phase,m,k,d),remote(b,j,d)
            noisy = bool(early and i)
            if u==a and v==b:
                # In a holding step a pulse between switches can remove
                # eligibility for the empty-gap event.
                assert not noisy or (x or y)
            nxt[u,v,noisy] += w
        same = nxt.pop((a,b,False),0)
        struck = nxt.pop((a,b,True),0)
        leave = 32-same-struck
        assert leave>0 and sum(nxt.values())==leave
        # right, empty, right and empty, order of slip (three), waits (three)
        out = [0,0,0,0,0,0,32*int(x),32*int(y),32]
        for (u,v,noisy),w in nxt.items():
            child = visit(u,v)
            for index in (0,6,7,8):
                out[index] += w*child[index]
            if not noisy:
                out[1] += w*child[1]
                out[2] += w*child[2]
            if x and y:
                if u[6]<0 and type(v) is tuple:
                    for index in (3,4,5):
                        out[index] += w*child[index]
                else:
                    out[3+(1 if u[6]<0 else 0)-(1 if type(v) is tuple else 0)+1] += w
        return tuple(F(item,32-same if i in (1,2) else leave) for i,item in enumerate(out))

    results = visit(LOCAL,REMOTE)
    visit.cache_clear()
    return results


def cell(k,d,r):
    sums = tuple((x+y)/2 for x,y in zip(one(0,k,d,r),one(1,k,d,r)))
    p,quiet,blind_win,first,both,last,t,u,s = sums
    assert first+both+last==1 and 0<=both<=quiet<=1
    assert 2*blind_win==quiet and p<=1-quiet/2
    assert u==F(50,3)
    assert s>=max(t,u)+d
    return (first,both,last,quiet,blind_win,p-blind_win,p,1-quiet/2,p/2,(1-p)/2,t,u,s)


def coupled(m,d):
    @cache
    def joint(a,b,e):
        if done(a,e) and done(b,e):
            return tuple(int((a[2]==m,b[2]==m)==pair) for pair in
                         ((1,1),(1,0),(0,1),(0,0)))
        phase = -1 if e==0 else 1
        children = Counter((local(a,j,phase,m,6,d),local(b,j,phase,m,9,d),remote(e,j,d))
                           for j in range(4))
        hold = children.pop((a,b,e),0)
        assert hold<4
        values = [0]*4
        for child,n in children.items():
            for i,p in enumerate(joint(*child)):
                values[i] += n*p
        return tuple(F(x,4-hold) for x in values)

    result = joint(LOCAL,LOCAL,REMOTE)
    joint.cache_clear()
    return result


def run():
    records,pairs = [],[]
    for d in (0,7):
        for r in (0,1,2):
            for k in range(6,13) if r==2 else (6,9,12):
                values = cell(k,d,r)
                records.append((k,d,('0','1/2','1')[r],*row(values)))
                if r==2 and k==6:
                    expected = values[6]
        pair = tuple((u+v)/2 for u,v in zip(coupled(0,d),coupled(1,d)))
        assert sum(pair)==1 and pair[0]+pair[2]==F(1,2) and pair[0]+pair[1]==expected
        pairs.append((d,*row(pair)))
    local.cache_clear()
    remote.cache_clear()
    return {'mirror.csv':csv('K,d,r,'+','.join(FIELDS),records),
            'paired.csv':csv('d,both,six_only,nine_only,neither',pairs)}


if __name__=='__main__':
    print(run()['mirror.csv'])
