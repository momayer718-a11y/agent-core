"""Read-only independent replay. Python 3.14, standard library, no generator imports."""
from collections import Counter, defaultdict
from functools import cache
from itertools import product
from math import comb, gcd
from pathlib import Path


def read(name):
    return [row.split() for row in Path(name+'.txt').read_text().splitlines()[1:]]


def binary(n):
    for bits in product('01', repeat=n):
        if len(set(bits)) > 1:
            yield ''.join(bits)


def terrains(n):
    for x in binary(n):
        yield x.replace('0','+').replace('1','-')


def act(t,s,k):
    n = len(t)
    i = k % n
    r = (i-1) % n
    z = s[r:]+s[:r]
    if k < n:
        if z[1:3] != ('10' if t[i]=='+' else '01'):
            return s,0
    elif z[:4] not in ('1100','0011'):
        return s,0
    d = 1 if z[1]=='1' else -1
    z = z[0]+z[2]+z[1]+z[3:]
    return z[-r:]+z[:-r],d


def graph(t):
    g = {}
    for s in binary(len(t)):
        g[s] = [(u,k,d) for k in range(2*len(t)) for u,d in [act(t,s,k)] if d]
    return g


def parts(g):
    back = defaultdict(list)
    for s,lst in g.items():
        for y,k,d in lst:
            back[y].append(s)
    order, seen = [],set()
    for x in g:
        stack = [(x,False)]
        while stack:
            v,done = stack.pop()
            if done:
                order.append(v)
            elif v not in seen:
                seen.add(v)
                stack.append((v,True))
                stack.extend((y,False) for y,*_ in g[v])
    while order:
        v = order.pop()
        if v not in seen:
            continue
        seen.remove(v)
        group = [v]
        for x in group:
            for y in back[x]:
                if y in seen:
                    seen.remove(y)
                    group.append(y)
        if len(group)>1:
            yield set(group)
    assert not seen


def plus(v,k,d,n):
    h = v.copy()
    h[k] += 1
    if k % n == 0:
        h[-1] += d
        if k >= n:
            h[-2] += d
    return h


def loops(g,comp,n):
    # Actual directed round trips instead of signed fundamental cycles.
    rev = defaultdict(list)
    for x in sorted(comp):
        for y,k,d in g[x]:
            if y in comp:
                rev[y].append((x,k,d))

    def paths(table):
        start = max(comp)
        order = [start]
        cost = {start:[0]*(2*n+2)}
        for v in order:
            for u,k,d in table[v]:
                if u in comp and u not in cost:
                    cost[u] = plus(cost[v],k,d,n)
                    order.append(u)
        assert cost.keys() == comp
        return cost

    out, inc = paths(g), paths(rev)
    for y in comp:
        for x,k,d in rev[y]:
            h = plus(out[x],k,d,n)
            yield tuple(a+b for a,b in zip(h,inc[y]))


def rank(rows):
    # Normalize primitive integer rows, eliminate from the right.
    basis = {}
    for r in rows:
        while r and any(r):
            i = len(r)-1
            while not r[i]:
                i -= 1
            if i not in basis:
                div = gcd(*r)
                basis[i] = [x//div for x in r[:i+1]]
                break
            b = basis[i]
            r = [r[j]*b[i]-b[j]*r[i] for j in range(i)]
    return len(basis)


def test_cycles():
    table = {tuple([t,int(k)]): list(map(int,[f,z,*rest]))
             for t,f,k,z,*rest in read('first')+read('next')}
    assert len(table)==len(read('first'))+len(read('next'))==3720
    assert len(read('local'))==8
    for name,ns,expected in (
        ('first',range(4,10),[7086,41464,345432,1298,1028,800,960,0,0]),
        ('next',range(10,12),[29658,488888,5230600,3400,2842,2122,2714,0,0])):
        rows = read(name)
        assert all(len(r[0]) in ns for r in rows)
        assert [sum(int(r[1]) for r in rows),sum(int(r[3]) for r in rows),
                *(sum(int(r[1])*int(r[j]) for r in rows) for j in range(3,10))]==expected
    for n in range(4,12):
        freq = Counter(min(t[i:]+t[:i] for i in range(n)) for t in terrains(n))
        local = [0]*6
        for t,q in freq.items():
            cuts = {j for i in range(n) if t[i]=='+' and t[(i+2)%n]=='-' for j in (i,(i+2)%n)}
            monitored = {j for i in range(n) if t[i]!=t[(i+2)%n] for j in (i,(i+2)%n)}
            assert bool(cuts) == bool(monitored)
            flags = [[0]*6 for _ in range(n)]
            g = graph(t)
            for comp in parts(g):
                k = next(iter(comp)).count('1')
                local[0] += 1
                for x in comp:
                    for y,j,d in g[x]:
                        if y in comp:
                            local[1] += 1
                            if j-n in monitored:
                                local[2] += 1
                                local[5] += (d==1)==(t[j-n]=='+')
                walks = set(loops(g,comp,n))
                winds = any(v[-1] for v in walks)
                if not monitored:
                    local[3] += 1
                    local[4] += winds
                    assert not winds
                for i in monitored:
                    assert all(v[-1]==(v[i]-v[i+n])*(1 if t[i]=='+' else -1) for v in walks)
                if not winds:
                    continue
                flags[k][0] = 1
                for mode in range(5):
                    logs = []
                    for v in walks:
                        a,b = v[:n],v[n:2*n]
                        if mode==4:
                            logs.append(v[:-1])
                        else:
                            logs.append((a if mode&1 else (sum(a),)) + (b if mode&2 else (sum(b),)))
                    flags[k][mode+1] |= rank(logs) < rank([r+(v[-1],) for r,v in zip(logs,walks)])
            for k in range(1,n):
                assert table.pop((t,k)) == [q,comb(n,k),*flags[k]],(t,k)
        assert [n,*local] == list(map(int,read('local')[n-4]))
        assert not any(local[4:])
    assert not table
    print('cycles + local OK',flush=True)


def free_search():
    data = read('open')
    cutoff = data.pop()
    assert cutoff[:3] == ['limit','8','13']
    budget = 6000000
    for n in range(4,9):
        rows = [r for r in data if int(r[0])==n]
        depth = 2*n if n<8 else 12
        assert all(r[6:]==['.']*7 for r in rows)
        assert [int(r[1]) for r in rows]==list(range(1,depth+1))
        counts = [0]*depth
        retained = 0
        starts = []
        for t in sorted(terrains(n),key=lambda t:t[::-1]):
            if any(t>t[j:]+t[:j] for j in range(n)):
                continue
            g = graph(t)
            for s in sorted(g,key=lambda s:s[::-1]):
                if all(t[i]==t[i-2] or s[i-1]==s[i]==('1' if t[i]=='+' else '0')
                       for i in range(n)):
                    starts.append((g,s))
        retained = len(starts)
        budget -= retained
        # Audit full levels one start at a time. The incomplete level is
        # checked by counting how many unique states fit in the unused budget.
        remain = budget-sum(int(r[4]) for r in rows)
        extra = 0
        for g,s in starts:
            layer = {(s,bytes(2*n)):0}
            for step in range(depth+int(n==8 and extra<remain)):
                nxt = {}
                for (x,log),w in layer.items():
                    for y,k,d in g[x]:
                        key = (y,log[:k]+bytes([log[k]+1])+log[k+1:])
                        val = w+d*int(k in (0,n))
                        old = nxt.setdefault(key,val)
                        if step<depth:
                            assert old==val
                layer = nxt
                if step<depth:
                    counts[step] += len(nxt)
                else:
                    extra += len(nxt)
        for row,c in zip(rows,counts):
            assert list(map(int,row[2:6])) == [(2**n-2)**2,retained,c,0]
        budget -= sum(counts)
        if n==8:
            assert extra>=budget==int(cutoff[-1])
    assert len(data)==56
    print('open levels + cutoff OK',flush=True)


@cache
def step8(t,s,a,b,who):
    n = len(t)
    slot = a if who=='A' else n+b
    y,d = act(t,s,slot)
    return y,(a+(who=='A'))%n,(b+(who=='B'))%n,slot,d


def scans():
    data = read('scan')
    assert len(data)==6272
    visited, kinds = set(),set()
    for t,s,aa,bb,ll,sz,*answers in data:
        a,b,l = map(int,[aa,bb,ll])
        assert len(t)==len(s)==4 and set(t)==set('+-') and set(s)==set('01')
        assert l in (1,2) and a in range(4) and b in range(4)
        visited.add((t,s,a,b,l))
        size = 1
        cells = {(0,0):{(s,bytes(8),0)}}
        for i,j in product(range(4*l+1),repeat=2):
            if not i+j:
                continue
            group = set()
            for who,prev in [('A',(i-1,j)),('B',(i,j-1))]:
                for x,h,w in cells.get(prev,()):
                    y,_,_,k,d = step8(t,x,(a+prev[0])%4,(b+prev[1])%4,who)
                    log = h[:k]+bytes([h[k]+1])+h[k+1:] if d else h
                    group.add((y,log,w+d*(k%4==0)))
            size += len(group)
            cells[i,j] = group
        assert size == int(sz)
        obs = defaultdict(set)
        for y,h,w in cells[4*l,4*l]:
            if y == s:
                obs[0,sum(h[:4]),sum(h[4:])].add(w)
                obs[1,h[:4],sum(h[4:])].add(w)
                obs[2,sum(h[:4]),h[4:]].add(w)
            else:
                obs[3,y,h].add(w)
        flags = [0]*4
        for (r,*_),vals in obs.items():
            for u,v in product(vals,repeat=2):
                if u<v:
                    bit = 2 if u*v==0 else 4 if u*v<0 else 8
                    flags[r] |= bit+1
                    kinds.add((l,r,bit))
        assert flags == list(map(int,answers))
    assert len(visited)==len(data)
    for lap,expected in [('1',[152,152,0,0,0,16,0]),('2',[736,688,224,336,440,640,0])]:
        assert [sum(bool(int(r[j])&bit) for r in data if r[4]==lap)
                for j,bit in [(6,1),(6,2),(6,4),(6,8),(7,1),(8,1),(9,1)]]==expected
    for t,s,aa,bb,ll,r,bit,u,p,v,q in read('examples'):
        a,b,l,r,bit,u,v = map(int,[aa,bb,ll,r,bit,u,v])
        kinds.remove((l,r,bit))
        assert u!=v and bit==(2 if u*v==0 else 4 if u*v<0 else 8)
        obs = []
        for route,w in [(p,u),(q,v)]:
            y,h,c,_ = run(t,s,a,b,route)
            assert (y==s)==(r<3) and c[0]==w
            assert route.count('A')==route.count('B')==4*l
            obs.append((y,h[:4] if r&1 else sum(h[:4]),h[4:] if r&2 else sum(h[4:])))
        assert obs[0]==obs[1]
    assert not kinds
    print('four-site cursors OK',flush=True)


def run(t,x,a,b,route):
    n = len(t)
    log, net = [0]*(2*n),[0]*n
    for w in route:
        assert w in 'AB'
        x,a,b,k,d = step8(t,x,a,b,w)
        log[k] += abs(d)
        net[k%n] += d
    return x,log,net,(a,b)


def copies():
    rows = read('copies')
    assert len(rows)==32
    for n,row in enumerate(rows,1):
        h0 = None
        for j,seq in enumerate(('bCaBdAcBd','dBbBdAaCc')):
            s = '1100'*n
            h,net = [0]*(8*n),[0]*(4*n)
            history = []
            for token in seq:
                # Reverse the within-block-copy order too.
                for i in reversed(range(n)):
                    k = 4*i+ord(token.upper())-65+4*n*token.islower()
                    s,d = act('+++-'*n,s,k)
                    assert d
                    h[k] += 1
                    net[k%(4*n)] += d
                assert s==s[:4]*n
                history.append(s[:4])
            assert s=='1010'*n and row[5+j].split(',')==history
            assert [n,sum(h[:4*n]),sum(h[4*n:])]==list(map(int,row[:3]))
            assert net[0]==int(row[3+j])
            if j:
                assert h==h0 and all(a-b==2 for a,b in zip(net0,net))
            h0,net0 = h,net
    print('nine moves + copies OK',flush=True)


T = '+++++++-'


def follow(state,w):
    return step8(T,*state,w)[:3]


def closure(root,side):
    # Keep two bits for the required downhill B events. Reject a path
    # once it has made one of its still-required events impossible.
    queue = [(root,0)]
    seen = set(queue)
    paths = {root:''}
    done = set()
    for v,mask in queue:
        if mask==3:
            done.add(v)
        for w in 'AB':
            x,a,b,k,d = step8(T,*v,w)
            bits = mask
            if k==9 and d==1 and side==0:
                bits |= 1
            if k==13 and d==1 and side==0:
                bits |= 2
            if k==15 and d==-1 and side==1:
                bits = 3
            if not bits&1 and x[:2]!='11' or not bits&2 and x[-2:]!='00':
                continue
            u = x,a,b
            if (u,bits) not in seen:
                seen.add((u,bits))
                queue.append((u,bits))
                paths[u] = paths[v]+w
    assert len(paths)==len(seen)
    return paths,done


def fixed():
    required = {(s,a,b) for s in binary(8) if s[:2]=='11' and s[-2:]=='00' and s.count('1')==4
                for a,b in product(range(8),repeat=2)}
    possible = set()
    for s,a,b,*info in read('reach'):
        start = s,int(a),int(b)
        required.remove(start)
        l,u = closure(start,0)
        r,v = closure(start,1)
        assert [len(l),len(r),len(u),len(v),len(u&v)]==list(map(int,info))
        if u&v:
            possible.add(start)
    assert not required and len(possible)==74
    assert [sum(int(r[i])>0 for r in read('reach')) for i in [5,6]]==[106,352]
    assert {int(r[7]) for r in read('reach')}=={0,1577}
    for s,a,b,na,nb,c1,c2,p,q in read('allstarts'):
        a,b,na,nb = map(int,(a,b,na,nb))
        possible.remove((s,a,b))
        assert p.count('A')==q.count('A')==na and p.count('B')==q.count('B')==nb
        x,h,f,uv = run(T,s,a,b,p)
        y,j,g,rs = run(T,s,a,b,q)
        assert x==y=='01101001' and uv==rs==(1,2) and h==j
        assert all(i-k==2 for i,k in zip(f,g))
        assert (f[0],g[0])==(int(c1),int(c2))
    assert not possible
    print('eight-site reachability + all schedules OK',flush=True)


def bridge():
    data = [line.split() for line in Path('bridge.txt').read_text().splitlines()]
    assert data[0]==['start','11110000','0','0'] and data[1]==['hub','01101001','1','2','146']
    assert data[2][0]=='prefix'
    route = data[2][1:]
    hub = ('01101001',1,2)
    for p in route:
        y,_,_,uv = run(T,'11110000',0,0,p)
        assert (y,*uv)==hub
    for tag,c,p in data[3:-3]:
        assert tag=='cycle'
        y,_,_,uv = run(T,*hub,p)
        assert (y,*uv)==hub
        route[int(c)<0] += p*abs(int(c))
    assert route==read('allstarts')[0][-2:]
    for w,p in enumerate(route):
        assert data[-2+w]==['schedule',p]
        y,h,c,uv = run(T,'11110000',0,0,p)
        assert (y,*uv)==hub and c[0]==8-2*w
        assert data[-3]==['counts',*map(str,[*h,p.count('A'),p.count('B')])]
    print('return walk decomposition OK',flush=True)


def failed_pivots():
    # Recheck the first eight unit-pivot failures. Build paths from strings
    # and track combination weights as sparse dictionaries.
    root = '11110000',0,0
    l,u = closure(root,0)
    r,v = closure(root,1)
    common = u&v

    def key(x):
        return (int(x[0][::-1],2),*x[1:])

    back = defaultdict(list)
    for x in sorted(common,key=key):
        for w in 'AB':
            back[follow(x,w)].append((x,w))
    assert set(back)==common
    assert len(Path('unit.txt').read_text().splitlines())==8
    for line,hub in zip(Path('unit.txt').read_text().splitlines(),
                        sorted(common,key=lambda x:(len(l[x])+len(r[x]),key(x)))[:8]):
        out = {hub:''}
        inc = {hub:''}
        for paths in (out,inc):
            q = [hub]
            for x in q:
                options = back[x] if paths is inc else [(follow(x,w),w) for w in 'AB']
                for y,w in options:
                    if y not in paths:
                        paths[y] = w+paths[x] if paths is inc else paths[x]+w
                        q.append(y)
            assert set(paths)==common
        rows = {}
        for x in common:
            for w in 'AB':
                p = out[x]+w+inc[follow(x,w)]
                _,log,_,_ = run(T,*hub,p)
                t = tuple(log)+(p.count('A')//8,p.count('B')//8)
                rows[t] = min(rows.get(t,p),p,key=lambda z:(len(z),z))
        assert line.split()==['miss',*map(str,key(hub)),str(len(rows))]
        mat = [(row,{i:1}) for i,row in enumerate(sorted(rows,key=lambda t:(len(rows[t]),rows[t])))]
        rhs = [j-i for i,j in zip(run(T,*root,l[hub])[1],run(T,*root,r[hub])[1])]
        rhs += [(r[hub].count(w)-l[hub].count(w))//8 for w in 'AB']
        while True:
            choices = [(sum(abs(x) for x in c.values()),sum(abs(x) for x in z),i,j)
                       for i,(z,c) in enumerate(mat) for j,b in enumerate(z) if b in (-1,1)]
            if not choices:
                break
            _,_,i,j = min(choices)
            h,b = mat.pop(i)
            for z,c in [*mat,(rhs,{})]:
                if z[j]:
                    k = z[j]//h[j]
                    for a,t in b.items():
                        c[a] = c.get(a,0)-k*t
            def update(z):
                return [y-z[j]//h[j]*x for x,y in zip(h,z)]
            mat = [(update(z),c) for z,c in mat]
            rhs = update(rhs)
            assert any(rhs)
        assert all(x%2==0 for z,_ in mat for x in z) and all(x%2==0 for x in rhs)
    print('unit pivot misses OK',flush=True)


if __name__=='__main__':
    if not __debug__:
        raise RuntimeError('run with assertions enabled')
    test_cycles()
    free_search()
    scans()
    copies()
    fixed()
    bridge()
    failed_pivots()
    print('OK')
