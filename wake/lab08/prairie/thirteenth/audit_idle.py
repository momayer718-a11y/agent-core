"""Reference simulator. One byte per switch, with the rest setting normalized."""
from collections import Counter
from audit_tracks import ALL,FORMS,types,flags,numbers,physical,table

SOURCES = (1,2,3)


def transform(L,seed,rest):
    # Express the factory settings in survey coordinates, not vice versa.
    p = shifted = lane = 0
    for i in range(L):
        bit = i%2
        chosen = 2*i+((lane>>(1-bit))&1)
        opposite = chosen^1
        bend = (seed>>chosen)&1
        p += ((seed>>opposite)&1 ^ bend) << i
        shifted += ((rest>>chosen)&1 ^ bend) << (2*i)
        shifted += ((rest>>opposite)&1 ^ bend) << (2*i+1)
        if bend:
            lane ^= 1<<bit
    return p,shifted,lane


class Station:
    def __init__(self,L,g,rest):
        self.L = L
        self.g = g
        self.d = 2*L
        self.all = (1<<self.d)-1
        self.home = flags(rest,self.d)
        self.out,self.use = physical(L)
        self.end = self.out[rest][0]
        self.keys = {}
        self.states = []
        self.marks = []
        self.here = []
        self.travel = []
        self.projection = {}
        self.starts = []
        for seed in range(self.all+1):
            t = self.out[seed][0]
            actual = self.routes(self.index(bytes(flags(seed,self.d))))[0][0]
            b = self.here[actual]
            if t==b:
                continue
            roots = tuple(x for x,_ in self.routes(actual))
            D = self.use[self.marks[actual]][0]
            p,shift,target = transform(L,seed,rest)
            assert target==t
            banned = b,self.here[roots[0]],self.end
            self.starts.append((p,shift,t,D,banned,roots))

    def index(self,desc):
        if desc not in self.keys:
            self.keys[desc] = len(self.states)
            self.states.append(desc)
            setting = sum((x%2)<<k for k,x in enumerate(desc))
            self.marks.append(setting)
            self.here.append(self.out[setting][0])
            self.travel.append(None)
        return self.keys[desc]

    def routes(self,u):
        if self.travel[u] is None:
            w = self.states[u]
            edges = []
            for used in (*self.use[self.marks[u]],0):
                changed = bytearray()
                idle = 0
                for k,old in enumerate(w):
                    if used & (1<<k):
                        new = 1-old%2
                    elif old//2+1>=self.g:
                        new = self.g*2+self.home[k]
                        idle |= 1<<k
                    else:
                        new = old+2
                    changed.append(new)
                edges.append((self.index(bytes(changed)),idle))
            self.travel[u] = edges
        return self.travel[u]

    def on_path(self,D,u):
        key = D,u
        if key not in self.projection:
            self.projection[key] = bytes(x for k,x in enumerate(self.states[u]) if D & (1<<k))
        return self.projection[key]


def references(L,g):
    checked = set()
    for ph,rest in types(L):
        m = Station(L,g,rest)
        for p,shift,*_ in m.starts:
            assert (p,shift) not in checked
            checked.add((p,shift))
        yield ph,m
    assert len(checked)=={3:256,4:3072}[L]


def examine(m,counts,bill):
    out,loc,mark = m.out,m.here,m.marks
    L,g = m.L,m.g
    for p,shift,t,D,(bad,e,home),roots in m.starts:
        # Equal suffixes are combined with multiplicities at the same depth.
        for j in ALL:
            if j!=bad:
                claim = 'old' if t==j else 'other'
                k = 'hit' if home==j else 'miss'
                for h in range(7):
                    counts[L,g,h,claim,k,0] += 729*2**L
        active = {(*roots,0,0,0):1}
        for h in range(7):
            upcoming = Counter()
            mul = (3**(6-h))*(2**L)
            for (f,a,b,c,n,df,dn,changed),num in active.items():
                F,A,B,C,N = m.routes(f),m.routes(a),m.routes(b),m.routes(c),m.routes(n)
                if h<6:
                    for i in SOURCES:
                        d = changed+(out[mark[f]][i]!=out[mark[n]][i])
                        x = df|F[i][1] if h+1>=g else 0
                        y = dn|N[i][1] if h+1>=g else 0
                        upcoming[F[i][0],A[i][0],B[i][0],C[i][0],N[i][0],x,y,d] += num
                j = loc[f]
                if j in (bad,e,loc[n],loc[a],loc[b],loc[c]):
                    continue
                claim = FORMS[t!=j]
                k = 'hit' if home==j else 'miss'
                key = L,g,h,claim,k
                passed = (True,mark[f]&D==mark[n]&D,m.on_path(D,f)==m.on_path(D,n),
                          df&D==dn&D==D,df==dn==m.all,j!=home)
                for z,test in enumerate(passed,1):
                    if not test:
                        break
                    counts[(*key,z)] += num*mul
                else:
                    r = 0
                    for i in SOURCES:
                        v,w = F[i][0],N[i][0]
                        if loc[v]==j and j not in (loc[w],loc[A[i][0]],loc[B[i][0]],loc[C[i][0]]):
                            r += m.on_path(D,v)==m.on_path(D,w)
                    counts[(*key,7)] += num*mul*(r>0)
                    counts[(*key,8)] += num*mul*(r==3)
                    bill[L,g,h,claim,changed,r] += num*mul
            active = upcoming


def check():
    counts = Counter()
    bill = Counter()
    for L in (3,4):
        for g in (2,3):
            for _,m in references(L,g):
                examine(m,counts,bill)
    for row in table('spring'):
        k = (*numbers(row,'L g h'),row['claim'])
        groups = ('hit','miss') if row['rest']=='all' else (row['rest'],)
        for i,v in enumerate(list(row.values())[5:]):
            assert int(v)==sum(counts[(*k,u,i)] for u in groups),(k,i,v)
    assert bill=={(*numbers(r,'L g h'),r['claim'],*numbers(r,'moved next_count')):int(r['cases'])
                  for r in table('spring_cost')}
    print('Individual aging switches verified from all raw starts in rest coordinates.',flush=True)
