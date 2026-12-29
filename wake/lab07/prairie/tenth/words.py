"""Exact searches over all finite absence schedules and the ordinary infinite tail."""
from collections import deque,defaultdict
from itertools import product
from bed import roots,cycle,tsv,live,pack,loss

PHYS = 'trial state core live dry wet safe stable possible'
GROUP = 'trial test W U witness length count status vertices through'
PAIR = 'trial w u day test comparison w_only u_only status vertices through'
REPAIR = 'trial source index state goal witness length vertices'
STUCK = 'trial state dry wet'


class Machine:
    def __init__(self,o):
        b = o.bed
        self.W,self.U = cycle(o.W),cycle(o.U)
        self.fail = cycle(b.roll(b.day(self.W[13],True)))
        self.early = cycle(b.roll(b.day(o.W.states[2],True)))
        assert len(self.fail)==3 and len(self.early)==1
        self.edges = {}
        for starts in (self.W+self.U,self.early):
            todo = list(starts)
            for h in todo:
                if h in self.edges:
                    continue
                self.edges[h] = b.day(h,True),b.day(h)
                todo.extend(self.edges[h])
            if starts!=self.early:
                self.core = set(self.edges)
        assert len(self.edges)<=40625
        self.active = {h for h in self.edges if live(h)}
        self.safe,self.stable = set(),set()
        parents = defaultdict(list)
        for h,(z,y) in self.edges.items():
            t = loss(b.roll(h))
            if t.kind=='H':
                self.safe.add(h)
            if t.stable:
                self.stable.add(h)
            parents[z].append(h)
            parents[y].append(h)
        todo = list(self.stable)
        self.possible = set(todo)
        for h in todo:
            for s in parents[h]:
                if s not in self.possible:
                    todo.append(s)
                    self.possible.add(s)
        self.closed = set(self.edges)-self.possible
        assert self.safe<=self.stable and self.safe<=self.active
        assert all(z in self.closed for h in self.closed for z in self.edges[h])

    def transition(self,h,digit,clean):
        if h is None:
            return None
        t = self.edges[h][digit]
        return t if not clean or t in self.active else None

    def judge(self,h,test):
        return h in {'P':self.active,'S':self.safe,'R':self.stable}[test]

    def all_phases(self,clean):
        # None preserves any elimination. Ordinary merges carry no such flag.
        def advance(pair,digit):
            return tuple(frozenset(self.transition(h,digit,clean) for h in bag) for bag in pair)
        def label(bag,test):
            allowed = [self.judge(h,test) for h in bag]
            return 'A' if all(allowed) else 'Y' if any(allowed) else 'N'
        def inspect(pair):
            for test in 'PS' if clean else 'R':
                key = (test,*(label(bag,test) for bag in pair))
                yield key
        return search((self.W,self.U),advance,inspect,300000,0)

    def two(self,w,u,test):
        def advance(pair,digit):
            return tuple(self.transition(h,digit,test=='S') for h in pair)
        def inspect(pair):
            a,b = (self.judge(h,test) for h in pair)
            if a!=b:
                yield '+' if a else '-'
        return search((w,u),advance,inspect,100000,2)

    def find(self,h,goal):
        queue = deque([(h,'')])
        seen = {(h,False)}
        while queue:
            s,prefix = queue.popleft()
            for i,n in enumerate(self.edges[s]):
                w = prefix+str(i)
                key = n,'0' in w
                if key[1] and n in goal:
                    return w,len(seen)
                if key not in seen:
                    seen.add(key)
                    queue.append((n,w))
        assert not {s for s,missed in seen if missed}.intersection(goal)
        return '-',len(seen)


def search(source,advance,inspect,limit,stop):
    # Only a transition ending in 0 can complete a word, even when its target was seen.
    first = advance(source,0)
    seen = {first}
    cert = {v:'0' for v in inspect(first)}
    todo = deque([(first,'0')])
    while todo:
        s,w = todo.popleft()
        for i in (0,1):
            n = advance(s,i)
            if i==0:
                for v in inspect(n):
                    cert.setdefault(v,w+'0')
                if stop and len(cert)==stop:
                    return cert,'both',len(seen),len(w)
            if n not in seen:
                if len(seen)>=limit:
                    return cert,'limit',len(seen),len(w)
                seen.add(n)
                todo.append((n,w+str(i)))
    return cert,'closed',len(seen),'all'


def tables():
    nodes,bags,duos,again,trap = [],[],[],[],[]
    for o in roots():
        name = o.trial
        m = Machine(o)
        for h in sorted(m.edges):
            no,yes = m.edges[h]
            nodes.append((name,pack(h),int(h in m.core),int(live(h)),pack(no),pack(yes),
                          int(h in m.safe),int(h in m.stable),int(h in m.possible)))
            if h in m.closed:
                trap.append((name,pack(h),pack(no),pack(yes)))
        for what,states in [('late',m.fail),('early',m.early)]:
            for i,h in enumerate(states):
                for goal,region in [('save',m.stable),('lose',m.closed)]:
                    word,n = m.find(h,region)
                    again.append((name,what,i,pack(h),goal,word,len(word) if word!='-' else 0,n))
        for clean in [True,False]:
            cert,status,n,through = m.all_phases(clean)
            for test,w,u in product('PS' if clean else 'R','AYN','AYN'):
                word = cert.get((test,w,u),'?' if status=='limit' else '-')
                bags.append((name,test,w,u,word,len(word) if word[0] in '01' else 0,
                             word.count('0'),status,n,through))
        for (i,w),(j,u),test in product(enumerate(m.W),enumerate(m.U),'SR'):
            match = next((d for d in range(4,48) if (d-4)%22==i and (d-1)%4==j),0)
            cert,status,n,through = m.two(w,u,test)
            missing = '?' if status=='limit' else '-'
            kind = ('both' if len(cert)==2 else 'open' if status=='limit' else
                    'W' if '+' in cert else 'U' if '-' in cert else 'same')
            duos.append((name,i,j,match,test,kind,cert.get('+',missing),cert.get('-',missing),
                         status,n,through))
    return {'states.tsv':tsv(PHYS,nodes),'ensembles.tsv':tsv(GROUP,bags),
            'languages.tsv':tsv(PAIR,duos),'rescue.tsv':tsv(REPAIR,again),
            'closed.tsv':tsv(STUCK,trap)}
