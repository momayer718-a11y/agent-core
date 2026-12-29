"""Coupled differential loads and exact event integration. No load can see the wiring."""
from fractions import Fraction as F
from functools import lru_cache


def level(load2, edges, f2):
    """Slowest block first. Torques in the subset search are scaled by two."""
    if not f2 or not edges or len(set(load2)) == 1:
        return tuple(F(2,t) for t in load2)
    n = len(load2)
    pool = (1 << n)-1
    arcs = [(1<<u,1<<v) for u,v in edges]
    answer = [None]*n
    adjusted = list(load2)
    while pool:
        # S must carry at least its own demand minus F for each outbound edge.
        value, size, group = 0,1,0
        s = pool
        while s:
            count = s.bit_count()
            cost = sum(adjusted[k] for k in range(n) if s & (1<<k))
            cost -= f2*sum(bool(s&a) != bool(s&b) for a,b in arcs)
            if cost*size > value*count or (cost*size == value*count and count > size):
                value,size,group = cost,count,s
            s = (s-1)&pool
        assert group and value > 0
        pace = F(2*size,value)
        for k in range(n):
            if group & (1<<k):
                answer[k] = pace
        keep = []
        for a,b in arcs:
            if a & group and b & group:
                continue
            if a & group:
                adjusted[b.bit_length()-1] += f2
            elif b & group:
                adjusted[a.bit_length()-1] += f2
            else:
                keep.append((a,b))
        arcs = keep
        pool ^= group
    return tuple(answer)


@lru_cache(maxsize=45000)
def flow(b,c,load,f2,route,carriers):
    m = len(route)
    weights = [2*(b+c)]*m
    weights[0] += 2*load
    for i in carriers:
        weights[i] += 2*c
    speeds = level(tuple(weights), [(i,j) for i,j in enumerate(route) if i!=j], f2)
    differences = tuple(abs(speeds[i]-speeds[j]) for i,j in enumerate(route))
    loss = b*sum(speeds)
    near = load*speeds[0]
    remote = c*sum(speeds[i]+speeds[j] for i,j in enumerate(carriers))
    heat = F(f2,2)*sum(differences)
    assert min(speeds)>0 and loss+near+remote+heat == m
    return speeds,differences,loss,near,remote,heat


def word(route):
    return ''.join(str(k) for k in route)


def actual(route):
    return sum(k == j for k,j in enumerate(route))


def circle(m):
    return tuple(((i+1)%m,i) for i in range(m))


FIELDS = ['first','off','last','at_top','final','bearing','switches','time',
          'raised','remote_work','base_loss','index_loss','segments']
TRACE = ['arm','phase','start','dt','before','support','speed','diff','turned','after',
         'residual','raised','remote_work','base_loss','index_loss']


def operate(rails,b,c,w,h,f2,arm='moving',trace=None,limit=128):
    """Visit discontinuities only. Coordinates between two events change linearly."""
    m = len(rails)
    initial = tuple(rail[0] for rail in rails)
    route = initial
    detent = [0]*m
    residue = [F(0)]*m
    first = last = top = off = None
    clock = raised = remote = drag = friction = F(0)
    count = steps = 0
    for phase in ('free','slack','raise','settle'):
        load = w if phase == 'raise' and arm != 'empty' else 0
        remaining = F(h if phase == 'raise' else 1)
        while remaining:
            if count == limit:
                return None
            count += 1
            bearing = initial if arm == 'parallel' else route
            v,rate,lift_drag,power,output,heat = flow(b,c,load,f2,route,bearing)
            candidates = [(1-residue[k])/r for k,r in enumerate(rate) if r]
            if phase == 'settle':
                dt = min(candidates) if candidates else F(1)
                if not candidates:
                    remaining = 0
            else:
                dt = min([remaining/v[0], *candidates])
                remaining -= dt*v[0]
            assert dt>0 and remaining>=0
            clock += dt
            raised += power*dt
            remote += output*dt
            drag += lift_drag*dt
            friction += heat*dt
            turned = []
            for i,r in enumerate(rate):
                residue[i] += dt*r
                assert 0 <= residue[i] <= 1
                if residue[i] == 1:
                    residue[i] = F(0)
                    turned.append(i)
            before = route
            if turned:
                if first is None:
                    first = clock
                last = clock
                steps += len(turned)
                for i in turned:
                    detent[i] = (detent[i]+1)%len(rails[i])
                route = tuple(opts[detent[i]] for i,opts in enumerate(rails))
            if trace is not None:
                group = lambda xs: ' '.join(map(str,xs))
                trace.append((arm,phase,clock-dt,dt,word(before),word(bearing),group(v),
                              group(rate),group(turned),word(route),group(residue),
                              power*dt,output*dt,lift_drag*dt,heat*dt))
        if phase == 'raise':
            top,off = route,clock
    assert m*clock == raised+remote+drag+friction
    assert raised == (0 if arm == 'empty' else w*h)
    assert all(r==0 for r in rate) and remote>0
    return (first,off,last,word(top),word(route),word(bearing),steps,clock,raised,
            remote,drag,friction,count)
