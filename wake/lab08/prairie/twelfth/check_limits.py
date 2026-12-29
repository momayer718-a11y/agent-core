"""Independent checks of the second and third items using prefix marginals
and one shared set of post-delay continuation values for each travel limit.
Index 0 is the driven chute here, even when installation B is driven.
"""
from collections import Counter,defaultdict
from fractions import Fraction as F
from functools import cache
from math import lcm
from separate import BASE,read,cells,advance,pulse,number,held,clear


def trigger(c,k,m):
    # Compute first-entry masses. The second coordinate of the priority
    # key counts the two rod extensions. Empty jobs and blocked clocks can hold.
    start = BASE[:2]+(m,0)
    hist = [Counter() for _ in range(2*c+k+1)]
    hist[0][start] = F(1,2)
    when = {start:0}
    prob = Counter()
    distance = {}
    expected = 0
    for t,layer in enumerate(hist):
        for z,n in layer.items():
            if z[3]==k:
                x,y,s = z[0][1],z[1][1],z[2]
                v = x,y,s,x,y,s
                i = m,int(s==0),v
                prob[i] += n
                distance[i] = min(when[z],distance.get(i,1000000))
                continue
            ways = Counter(advance(z,1,pulse(j,0,1),c,k)[0] for j in range(4))
            ways.pop(z,None)
            unit = n/sum(ways.values())
            expected += unit*4
            for dest,r in ways.items():
                a,b,h,w = dest
                j = a[1]+b[1]+w
                assert j>t
                hist[j][dest] += unit*r
                when[dest] = min(when.get(dest,1000000),when[z]+1)
    assert sum(prob.values())==F(1,2)
    return prob,distance,expected


def bend(x,y,h):
    return h if abs(x)==abs(y) else int(abs(x)<abs(y))


@cache
def transitions(v,c,delayed):
    # Unlike the primary implementation, the relative sign of the driving
    # impact is the independent variable here. Update two individual totals.
    x,y,h,a,b,l = v
    out = []
    for shaft,other in ((0,0),(1,0),(0,1),(1,1)):
        dx = -shaft if delayed else shaft
        caught = (h==0 and x*dx>0,h==1 and y*other<0)
        fixed = (l==0 and a*shaft>0,l==1 and b*other>0)
        bill = tuple(int(u>v) for u,v in (*zip(caught,fixed),*zip(fixed,caught)))
        X,Y = max(-c,min(c,x+dx)),max(-c,y-other)
        A,B = min(c,a+shaft),min(c,b+other)
        out.append(((X,Y,bend(X,Y,h),A,B,bend(A,B,l)),bill))
    return out


@cache
def remainder(v,c):
    # Mean number of further days, four signed job tallies, joint outcome
    # in order (both right, only live, only clamp, neither), shortest
    # continuation to any terminal error. Stays count toward time and cost.
    x,y,h,a,b,l = v
    if x==a==b==c and y==-c:
        return (0,0,0,0,0,*(int(2*h+l==k) for k in range(4))),0 if h else None
    totals = [4,0,0,0,0,0,0,0,0]
    shortest = None
    leave = 0
    for z,bill in transitions(v,c,False):
        for i,val in enumerate(bill,1):
            totals[i] += val
        if z==v:
            continue
        leave += 1
        cont,distance = remainder(z,c)
        if distance is not None:
            n = 1+distance
            shortest = n if shortest is None else min(n,shortest)
        for i,val in enumerate(cont):
            totals[i] += val
    return tuple(F(y,leave) for y in totals),shortest


def check_short(z,c,k,d,shortest):
    m = int(z['drive'])
    w = list(map(int,z['orders'].replace(' ','')))
    assert len(w)==shortest==int(z['days'])
    a = b = BASE
    first = slip = locked = affected = 0
    for t,j in enumerate(w,1):
        cam = -1 if slip else 1
        arrives = -1 if slip and t>slip+d else 1
        p,q = pulse(j,m,arrives),pulse(j,m,1)
        a,g = advance(a,cam,p,c,k)
        b,h = advance(b,1,q,c,k)
        if not first and a[3]:
            first = t
        if not slip and a[3]==k:
            slip = t
            assert held(a)==m
        if not affected and p!=q:
            affected = t
        if not locked and number(a[1-m])==-c and not (number(a[m])==c and held(a)==m):
            locked = t
    assert held(a)!=m and number(a[m])==c and number(a[1-m])==-c
    assert all(number(x)==c for x in b[:2])
    assert list(map(int,list(z.values())[-4:]))==[slip,first,locked,affected]


def check_cell(c,k,limit,goals,joints,examples):
    front = Counter()
    dist = {}
    wait = 0
    for m in (0,1):
        p,h,t = trigger(c,k,m)
        front.update(p)
        dist.update(h)
        wait += t
    # Common denominator for all the prefix flows. Extend them once per
    # extra delay day instead of constructing 21 different start-to-end graphs.
    scale = lcm(*(w.denominator for w in front.values()))
    flow = {i:int(n*scale) for i,n in front.items()}
    paid = [0]*4
    for d in range(limit+1):
        table = Counter()
        earliest = None
        score = [d*scale,*paid]
        for (m,start,v),n in flow.items():
            suffix,wrong = remainder(v,c)
            for i,s in enumerate(suffix[:5]):
                score[i] += s*n
            if start and wrong is not None:
                size = dist[m,start,v]+wrong
                earliest = size if earliest is None else min(size,earliest)
            for j,f in enumerate(suffix[5:]):
                if f:
                    table[m,start,1-j//2,1-j%2] += F(n*f,scale)
        assert sum(table.values())==1
        key = (c,k,d)
        assert table==joints[key],(key,'joint')
        def mass(i=-1,j=-1,l=-1):
            return sum(v for (_,a,b,t),v in table.items()
                       if i in (-1,a) and j in (-1,b) and l in (-1,t))
        p = (mass(1),mass(j=1),mass(l=1),mass(-1,1,1),mass(-1,1,0),
             mass(-1,0,1),mass(-1,0,0),mass(0,1),mass(1,0))
        values = (wait,*(F(r,scale) for r in score),*p,F(1,2),F(1,2),F(1,2))
        assert values==goals[key],(key,values,goals[key])
        assert (earliest is not None)==(key in examples)
        if earliest is not None:
            check_short(examples[key],c,k,d,earliest)
        if d==limit:
            break
        nxt = Counter()
        routes = {}
        charges = [v*4 for v in paid]
        for (m,start,v),n in flow.items():
            for after,bill in transitions(v,c,True):
                i = m,start,after
                nxt[i] += n
                length = dist[m,start,v]+1
                if i not in routes or length<routes[i]:
                    routes[i] = length
                for j,b in enumerate(bill):
                    charges[j] += b*n
        paid,flow,dist = charges,nxt,routes
        scale *= 4
        assert sum(flow.values())==scale


def audit():
    goals,joints,examples = {},defaultdict(dict),{}
    for file,width in (('steady',2),('lag',3)):
        def key(v):
            return (*v,0) if width==2 else v
        for i,val in cells(file,width).items():
            assert goals.setdefault(key(i),val)==val
        groups = defaultdict(dict)
        for i,(val,) in cells(file+'_joint',width+4).items():
            groups[key(i[:width])][i[width:]] = val
        for i,vals in groups.items():
            if i in joints:
                assert vals==joints[i]
            joints[i] = vals
        for z in read(file+'_reversals'):
            i = key(tuple(map(int,list(z.values())[:width])))
            if i in examples:
                assert examples[i]['orders']==z['orders'].replace(' ','')
            examples[i] = z
    assert len(goals)==36+252-9 and goals.keys()==joints.keys()
    for c in range(1,7):
        for k in sorted(set(range(1,7))|{2*c}):
            check_cell(c,k,20 if k in (3,2*c) else 0,goals,joints,examples)
        transitions.cache_clear()
        remainder.cache_clear()
        clear()
    return len(goals),len(examples)


if __name__=='__main__':
    print(audit())
