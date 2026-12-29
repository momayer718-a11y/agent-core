"""Integer mechanics, distributed comparisons and an independent use for the catches."""
from functools import lru_cache
from itertools import combinations, product

V = tuple(range(6))
FRAMES = {
    'A': tuple(product(range(3),range(3,6))),
    'B': ((0,1),(0,2),(0,3),(1,2),(1,4),(2,5),(3,4),(3,5),(4,5)),
}
ALL = 511
ZERO = (0,)*6
AT = (0,1,2,3,6,12,24)


def code(w):
    return format(w,'09b')


def csv(rows):
    return ''.join(','.join(map(str,line))+'\n' for line in rows)


class Frame:
    def __init__(self,name):
        self.name = name
        self.joints = tuple((i,j,256>>k) for k,(i,j) in enumerate(FRAMES[name]))
        self.ports = [[] for _ in V]
        for i,j,b in self.joints:
            self.ports[i].append((j,b))
            self.ports[j].append((i,b))
        self.full = tuple(tuple(sorted(sum(bits) for bits in
                               product(*[(0,b) for j,b in leads]))) for leads in self.ports)

    def pairs(self,w):
        return tuple((i,j) for i,j,b in self.joints if w&b)

    def reach(self,w):
        adj = [1<<i for i in V]
        for i,j in self.pairs(w):
            adj[i] |= 1<<j
            adj[j] |= 1<<i
        reach = list(adj)
        for _ in range(4):
            reach = [v | sum(1<<j for j in V if adj[j]&v) for v in reach]
        return tuple(reach)

    def action(self,w,x):
        load = [0]*6
        for i,j,b in self.joints:
            if b&w:
                u = x[j]-x[i]
                load[i] += u
                load[j] -= u
        return tuple(load)

    def intervene(self,w,x):
        # Only the post hoc scorer uses changes in individual coordinates.
        direct = 0
        for i in V:
            base = self.action(w,x)
            moved = list(x)
            moved[i] += 1
            shifted = self.action(w,moved)
            for j,b in self.ports[i]:
                if shifted[j]!=base[j]:
                    direct |= b
        return direct

    def marks(self,banks):
        on = off = 0
        for i,j,b in self.joints:
            if not banks[i] or not banks[j]:
                continue
            if all(m&b for m in banks[i]) and all(m&b for m in banks[j]):
                on |= b
            if not any(m&b for m in banks[i]) and not any(m&b for m in banks[j]):
                off |= b
        return on,off

    def compare(self,banks,before,x,after,extra=ZERO):
        # Each end provides at most eight (bit, candidate force) pairs per port.
        # No spring mask or release location enters the learner.
        offers = []
        for i,states in enumerate(banks):
            local = [(x[j]-x[i],b) for j,b in self.ports[i]]
            offers.append([(m,extra[i]+sum(z for z,b in local if m&b)) for m in states])
        keep = [set(states) for states in banks]
        for i,j,b in self.joints:
            dd = (after[j]-after[i])-16*(x[j]-x[i])+64*(before[j]-before[i])
            left = {(m&b,h) for m,h in offers[i]}
            right = {(m&b,h-dd) for m,h in offers[j]}
            # Always consult original offers, never partially revised ones.
            for m,h in offers[i]:
                if (m&b,h) not in right:
                    keep[i].discard(m)
            for m,h in offers[j]:
                if (m&b,h-dd) not in left:
                    keep[j].discard(m)
        return tuple(tuple(sorted(c)) for c in keep)

    def follow(self,xseries,banks=None,before=ZERO,first_extra=ZERO):
        if banks is None:
            banks = self.full
        yield banks
        for t,(x,y) in enumerate(zip(xseries,xseries[1:])):
            banks = self.compare(banks,before,x,y,first_extra if t==0 else ZERO)
            yield banks
            before = x

    def chain(self,w,root,n=24,base=0):
        # Each displacement is stored in units of 8**(-t).
        x = tuple(base+int(i==root) for i in V)
        return self.continue_motion(w,ZERO,x,n,acceleration=base)

    def continue_motion(self,w,prev,x,n,extra=ZERO,acceleration=0):
        series = [x]
        for t in range(n):
            elastic = self.action(w,x)
            y = tuple(16*x[i]-64*prev[i]+elastic[i]+extra[i]+acceleration*8**(t+1)
                      for i in V)
            series.append(y)
            prev,x = x,y
            extra = ZERO
        return series

    def first_motion(self,series):
        onset = [next((t for t,y in enumerate(series) if y[i]),None) for i in V]
        return sum(b for i,j,b in self.joints if onset[i] is not None and
                   onset[j] is not None and abs(onset[i]-onset[j])==1)

    def stretched(self,motion):
        return sum(b for i,j,b in self.joints if any(x[i]!=x[j] for x in motion))

    def truth_survives(self,w,banks):
        return all(sum(b for j,b in self.ports[i] if b&w) in banks[i] for i in V)

    def pulses(self,net,j,sources):
        lit = [i for i,b in self.ports[j] if b&net and i in sources]
        return lit[0] if len(lit)==1 else -1

    def score(self,w,net):
        counts = []
        for width in (1,2):
            right = missed = extra = wrong = 0
            for j in V:
                for send in combinations([i for i in V if i!=j],width):
                    want = self.pulses(w,j,send)
                    got = self.pulses(net,j,send)
                    if got==want:
                        right += 1
                    elif got==-1:
                        missed += 1
                    elif want==-1:
                        extra += 1
                    else:
                        wrong += 1
            counts.extend((right,missed,extra,wrong))
        lost = added = 0
        for v,u in zip(self.reach(w),self.reach(net)):
            lost += (v&~u).bit_count()
            added += (u&~v).bit_count()
        return (*counts,30-lost-added,lost,added)


Frame.score = lru_cache(maxsize=None)(Frame.score)
