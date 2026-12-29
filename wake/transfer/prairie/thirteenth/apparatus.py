"""Six reservoirs and elastic plates. All arithmetic uses integral scale factors."""
from collections import namedtuple
from functools import lru_cache
from itertools import combinations

NODES = tuple(range(6))
ZERO = (0,)*6
ALL = 511
UNIVERSE = (1<<512)-1
END = 24
CHECKS = (0,1,2,3,6,12,END)
# t is the time of the reading. Transfer uses the locks in that reading.
Reading = namedtuple('Reading','x v p banks on off rivals')
Event = namedtuple('Event','flow wet resistance force drop')
SILENT = Event(0,0,0,ZERO,0)


def bits(w):
    return f'{w:09b}'


def csv(lines):
    return ''.join(','.join(map(str,line))+'\n' for line in lines)


def indexes(word):
    while word:
        bit = word&-word
        yield bit.bit_length()-1
        word ^= bit


SETS = [tuple(indexes(i)) for i in range(256)]


def positions(t):
    return 1<<(t*t+2*t)


def liquid(t):
    return 1<<(2*t)


def level_error(state,t):
    # Divide by 6 * 16**t for the sum of squared deviations from 1/6.
    return 6*sum(v*v for v in state.p)-liquid(t)**2


class Rig:
    def __init__(self,kind):
        self.kind = kind
        self.edges = []
        self.ports = [[] for i in NODES]
        for i,j in combinations(NODES,2):
            if (i<3<=j if kind=='A' else i//3==j//3 or j-i==3):
                self.edges.append((i,j,256>>len(self.edges)))
        self.local = []
        for i,j,b in self.edges:
            a,c = 1<<len(self.ports[i]),1<<len(self.ports[j])
            self.local.append((i,j,b,a,c))
            self.ports[i].append((j,b))
            self.ports[j].append((i,b))
        self.actual = [tuple((i,j,b) for i,j,b in self.edges if w&b) for w in range(512)]
        self.order = [[sum(((w&b)>0)<<k for k,(j,b) in enumerate(row)) for row in self.ports]
                      for w in range(512)]
        groups = [[0]*8 for i in NODES]
        for w in range(512):
            for i,k in enumerate(self.order[w]):
                groups[i][k] |= 1<<w
        self.classes = [[0]*256 for i in NODES]
        for i in NODES:
            for bank in range(256):
                self.classes[i][bank] = sum(groups[i][k] for k in SETS[bank])
        self.marks = lru_cache(8192)(self._marks)

    def connected(self,w):
        reach = {0}
        for _ in range(5):
            for i,j,b in self.actual[w]:
                if i in reach or j in reach:
                    reach.update((i,j))
        return len(reach)==6

    def _marks(self,banks):
        on = off = 0
        for i,j,b,a,c in self.local:
            if not banks[i] or not banks[j]:
                continue
            if all(k&a for k in SETS[banks[i]]) and all(k&c for k in SETS[banks[j]]):
                on |= b
            if not any(k&a for k in SETS[banks[i]]) and not any(k&c for k in SETS[banks[j]]):
                off |= b
        return on,off

    def update(self,state,dx,force,scale):
        # A candidate's predicted force minus its plate's observed acceleration.
        # Only equality across a port matters. The comparison uses differences.
        rows = []
        for i,leads in enumerate(self.ports):
            a,b,c = (state.x[j]-state.x[i] for j,_ in leads)
            elastic = (0,a,b,a+b,c,a+c,b+c,a+b+c)
            rows.append([(k,scale*elastic[k]+force[i]-dx[i]) for k in SETS[state.banks[i]]])
        banks = list(state.banks)
        for i,j,edge,a,c in self.local:
            ll = {(bool(k&a),z) for k,z in rows[i]}
            rr = {(bool(k&c),z) for k,z in rows[j]}
            for k,z in rows[i]:
                if (bool(k&a),z) not in rr:
                    banks[i] &= ~(1<<k)
            for k,z in rows[j]:
                if (bool(k&c),z) not in ll:
                    banks[j] &= ~(1<<k)
        banks = tuple(banks)
        # This calculation is exclusively for the outside observer. Pair forces
        # sum to zero, hence a common residual across all plates must be zero.
        rivals = state.rivals
        if rivals.bit_count()>1:
            for i,row in enumerate(rows):
                rivals &= self.classes[i][sum(1<<k for k,z in row if z==0)]
        return banks,rivals

    def supply(self,t,state,allowed=ALL,friction=ALL):
        # D = 4**t. Velocities and displacements are in units of 1 / positions(t).
        # Transfer changes P by the old level difference in the next scale 4D.
        new = [4*p for p in state.p]
        q = [0]*6
        flow = wet = resist = work = 0
        for i,j,b in self.actual[state.on&allowed]:
            water = state.p[j]-state.p[i]
            if water==0:
                continue
            flow |= b
            new[i] += water
            new[j] -= water
            if not b&friction:
                continue
            wet |= b
            delta = state.v[j]-state.v[i]
            if delta:
                resist |= b
                q[i] += abs(water)*delta
                q[j] -= abs(water)*delta
                work += abs(water)*delta**2
        drop = 16*liquid(t)*work-sum(z*z for z in q)
        assert sum(new)==4*sum(state.p) and min(new)>=0
        assert sum(q)==0 and (drop>0)==bool(resist) and drop>=0
        return tuple(new),Event(flow,wet,resist,tuple(q),drop)

    def advance(self,w,t,state,allowed=ALL,friction=ALL):
        d = liquid(t)
        p,event = self.supply(t,state,allowed,friction)
        accel = list(event.force)
        for i,j,b in self.actual[w]:
            impulse = (state.x[j]-state.x[i])*d
            accel[i] += impulse
            accel[j] -= impulse
        v = tuple(8*d*a+b for a,b in zip(state.v,accel))
        x = tuple(8*d*a+b for a,b in zip(state.x,v))
        observed = tuple(a-8*d*b for a,b in zip(v,state.v))
        banks,possible = self.update(state,observed,event.force,d)
        on,off = self.marks(banks)
        return Reading(x,v,p,banks,on,off,possible),event

    def initial(self,root,store):
        x = tuple(int(i==root) for i in NODES)
        p = tuple(int(i==store) for i in NODES) if not isinstance(store,tuple) else store
        return Reading(x,x,p,(255,)*6,0,0,UNIVERSE)

    def run(self,w,root,store,law=None,end=END):
        state = self.initial(root,store)
        history = [state]
        events = []
        for t in range(end):
            allowed,damp = (ALL,ALL) if law is None else law(t)
            state,motion = self.advance(w,t,state,allowed,damp)
            history.append(state)
            events.append(motion)
        return history,events

    def faults(self,w,history):
        pattern = self.order[w]
        return (int(any(s.on&~w for s in history)),int(any(s.off&w for s in history)),
                int(any(not all(s.banks) for s in history)),
                int(any(any(not (word>>k&1) for k,word in zip(pattern,s.banks)) for s in history)))


def arrivals(history):
    return tuple(next((t for t,s in enumerate(history) if s.p[i]),-1) for i in NODES)


def first(states,test):
    return next((t for t,row in enumerate(states) if test(row)),-1)


def comparison(x,y):
    return -1 if x<y else int(x>y)


def union(values):
    ans = 0
    for v in values:
        ans |= v
    return ans
